"use client";

/**
 * Carte 3D de l'Aventure : Abidjan en relief (MapLibre GL, tuiles gratuites sans clé), librement explorable
 * (déplacement, zoom, rotation, inclinaison), avec ses rues, ses repères, ses communes et ses immeubles en volume.
 * Chaque incident d'entreprise est planté à son adresse ; un clic ouvre sa fenêtre (bulle sur ordinateur et
 * tablette, panneau en bas d'écran sur téléphone) avec le bouton qui ouvre le défi dans son instance Odoo.
 *
 * Appelé par app/aventure/page.tsx via next/dynamic (sans rendu serveur : WebGL n'existe que dans le navigateur).
 * Fond de carte OpenFreeMap, relief AWS Terrain Tiles : ces deux origines sont autorisées dans src/proxy.ts. Le
 * worker MapLibre est servi par le site (public/maplibre-gl-csp-worker.js, copié par scripts/copy-maplibre-worker.mjs)
 * car la CSP refuse les workers créés depuis un blob. La caméra ne bouge jamais d'elle-même : seulement sur une
 * demande explicite (`focus` : boutons « Vue d'ensemble », « Étape en cours », itinéraire).
 */
import "maplibre-gl/dist/maplibre-gl.css";
import {
  type ExpressionSpecification,
  type GeoJSONSource,
  type LngLatBoundsLike,
  Map as MapLibre,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
} from "maplibre-gl";
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { IncidentCard, type Stage, StageBadge, type StageStatus } from "./stage-list";

/** Distance (px) entre la pointe du marqueur et la bulle de l'incident. */
const POPUP_OFFSET = 70;
const STYLE_URL = "https://tiles.openfreemap.org/styles/liberty";
const TERRAIN_TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png";
const TERRAIN_ATTRIBUTION = "Relief : Mapzen Terrain Tiles (AWS)";
const TRAIL_DONE = "#14a36b";
const TRAIL_AHEAD = "#71717a";
const FOCUS_ZOOM = 15; // assez près pour voir les immeubles en volume (zoom 14 et plus)
// District d'Abidjan, de Songon à Bingerville et d'Anyama à Port-Bouët : on y circule librement.
const DISTRICT_BOUNDS: LngLatBoundsLike = [
  [-4.42, 5.1],
  [-3.7, 5.64],
];
const OVERVIEW = { padding: 50, pitch: 45, bearing: -12 };
const SAMPLES_PER_LEG = 24;

/** Demande de caméra venue de la page : `seq` change à chaque demande, même répétée. */
export type MapFocus = { target: number | "ensemble"; seq: number };

type XY = [number, number];

/** Point d'une courbe de Catmull-Rom entre p1 et p2 : le tracé serpente au lieu de dessiner des angles vifs. */
function catmullRom(p0: XY, p1: XY, p2: XY, p3: XY, t: number): XY {
  const t2 = t * t;
  const t3 = t2 * t;
  const f = (a: number, b: number, c: number, d: number) =>
    0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3);
  return [f(p0[0], p1[0], p2[0], p3[0]), f(p0[1], p1[1], p2[1], p3[1])];
}

/** Tracé au sol entre les incidents, dans l'ordre de difficulté : vert une fois gravi, en pointillés au-delà. */
function trailFeatures(stages: Stage[]): GeoJSON.FeatureCollection<GeoJSON.LineString, { statut: StageStatus }> {
  const pts = stages.map((s) => s.coordonnees);
  const features = stages.slice(0, -1).map((stage, i) => {
    const p0 = pts[Math.max(0, i - 1)];
    const p3 = pts[Math.min(pts.length - 1, i + 2)];
    const line = Array.from({ length: SAMPLES_PER_LEG + 1 }, (_, s) =>
      catmullRom(p0, pts[i], pts[i + 1], p3, s / SAMPLES_PER_LEG),
    );
    const statut: StageStatus = stage.statut === "terminee" ? "terminee" : "verrouillee";
    return {
      type: "Feature" as const,
      properties: { statut },
      geometry: { type: "LineString" as const, coordinates: line },
    };
  });
  return { type: "FeatureCollection", features };
}

function bounds(stages: Stage[]): LngLatBoundsLike {
  const lons = stages.map((s) => s.coordonnees[0]);
  const lats = stages.map((s) => s.coordonnees[1]);
  return [
    [Math.min(...lons), Math.min(...lats)],
    [Math.max(...lons), Math.max(...lats)],
  ];
}

function usePhone(): boolean {
  const [phone, setPhone] = useState(false);
  useEffect(() => {
    const query = window.matchMedia("(max-width: 639px)");
    const update = () => setPhone(query.matches);
    query.addEventListener("change", update);
    const first = setTimeout(update, 0);
    return () => {
      clearTimeout(first);
      query.removeEventListener("change", update);
    };
  }, []);
  return phone;
}

export default function AdventureMap({
  stages,
  selectedId,
  onSelect,
  focus,
  reducedMotion,
  onFailure,
}: {
  stages: Stage[];
  selectedId: number | null;
  onSelect: (id: number | null) => void;
  focus: MapFocus | null;
  reducedMotion: boolean;
  onFailure: () => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibre | null>(null);
  const popupRef = useRef<Popup | null>(null);
  const markers = useRef<Map<number, Marker>>(new Map());
  const stagesRef = useRef(stages);
  const onSelectRef = useRef(onSelect);
  const [ready, setReady] = useState(false);
  const [slots, setSlots] = useState<Map<number, HTMLElement>>(new Map());
  const popupBox = useRef<HTMLDivElement>(null);
  const [popupSlot] = useState(() => (typeof document === "undefined" ? null : document.createElement("div")));
  const phone = usePhone();

  useEffect(() => {
    stagesRef.current = stages;
    onSelectRef.current = onSelect;
  }, [stages, onSelect]);

  // Création de la carte, une seule fois : vue d'ensemble de la ville, puis exploration libre.
  useEffect(() => {
    if (!container.current) return;
    setWorkerUrl("/maplibre-gl-csp-worker.js");
    const map = new MapLibre({
      container: container.current,
      style: STYLE_URL,
      bounds: bounds(stagesRef.current),
      fitBoundsOptions: { padding: OVERVIEW.padding },
      pitch: OVERVIEW.pitch,
      bearing: OVERVIEW.bearing,
      maxPitch: 75,
      minZoom: 9.5,
      maxBounds: DISTRICT_BOUNDS,
      attributionControl: { compact: true, customAttribution: TERRAIN_ATTRIBUTION },
    });
    mapRef.current = map;
    map.addControl(new NavigationControl({ visualizePitch: true }), "top-left");
    // Fenêtre au-dessus des épingles, aux couleurs du site (thème clair ou sombre) au lieu du blanc de MapLibre.
    popupRef.current = new Popup({
      closeButton: false,
      closeOnClick: false,
      maxWidth: "340px",
      offset: POPUP_OFFSET,
      className:
        "z-20 [&_.maplibregl-popup-content]:rounded-2xl! [&_.maplibregl-popup-content]:bg-surface! [&_.maplibregl-popup-content]:p-3! [&_.maplibregl-popup-content]:shadow-xl! [&_.maplibregl-popup-tip]:hidden",
    });

    let loaded = false;
    const timeout = window.setTimeout(() => !loaded && onFailure(), 15000);
    map.on("error", () => {
      if (!loaded) onFailure();
    });

    // Un clic sur la carte (hors marqueur et hors fenêtre) ferme la fenêtre de l'incident.
    map.on("click", (e) => {
      const target = e.originalEvent.target as HTMLElement | null;
      if (target?.closest(".maplibregl-marker, .maplibregl-popup")) return;
      onSelectRef.current(null);
    });

    map.on("load", () => {
      loaded = true;
      window.clearTimeout(timeout);
      const firstSymbol = map.getStyle().layers.find((l) => l.type === "symbol")?.id;

      map.addSource("relief", { type: "raster-dem", tiles: [TERRAIN_TILES], encoding: "terrarium", tileSize: 256, maxzoom: 15 });
      map.addSource("relief-ombrage", { type: "raster-dem", tiles: [TERRAIN_TILES], encoding: "terrarium", tileSize: 256, maxzoom: 15 });
      map.addLayer(
        { id: "ombrage", type: "hillshade", source: "relief-ombrage", paint: { "hillshade-exaggeration": 0.2 } },
        firstSymbol,
      );
      map.setTerrain({ source: "relief", exaggeration: 1.2 });
      map.setSky({ "sky-color": "#9fd3f0", "horizon-color": "#f5ede4", "fog-color": "#f5ede4", "sky-horizon-blend": 0.6 });

      // Le tracé passe sous les noms de rues et de quartiers, qui restent lisibles.
      map.addSource("sentier-trace", { type: "geojson", data: trailFeatures(stagesRef.current) });
      const lineWidth: ExpressionSpecification = ["interpolate", ["linear"], ["zoom"], 10, 2.5, 15, 5];
      map.addLayer(
        {
          id: "sentier-trace-gravie",
          type: "line",
          source: "sentier-trace",
          filter: ["==", ["get", "statut"], "terminee"],
          layout: { "line-cap": "round", "line-join": "round" },
          paint: { "line-color": TRAIL_DONE, "line-width": lineWidth, "line-opacity": 0.9 },
        },
        firstSymbol,
      );
      map.addLayer(
        {
          id: "sentier-trace-a-venir",
          type: "line",
          source: "sentier-trace",
          filter: ["!=", ["get", "statut"], "terminee"],
          layout: { "line-join": "round" },
          paint: { "line-color": TRAIL_AHEAD, "line-width": lineWidth, "line-dasharray": [1.5, 1.5], "line-opacity": 0.7 },
        },
        firstSymbol,
      );

      const nextSlots = new Map<number, HTMLElement>();
      for (const stage of stagesRef.current) {
        const el = document.createElement("div");
        const marker = new Marker({ element: el, anchor: "bottom" }).setLngLat(stage.coordonnees).addTo(map);
        markers.current.set(stage.id, marker);
        nextSlots.set(stage.id, el);
      }
      setSlots(nextSlots);
      setReady(true);
    });

    const current = markers.current;
    return () => {
      window.clearTimeout(timeout);
      current.clear();
      popupRef.current?.remove();
      map.remove();
      mapRef.current = null;
    };
  }, [onFailure]);

  // Statuts mis à jour (retour d'un défi validé) : le tracé change de couleur.
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    (map.getSource("sentier-trace") as GeoJSONSource | undefined)?.setData(trailFeatures(stages));
  }, [ready, stages]);

  // Fenêtre de l'incident : bulle accrochée au marqueur, sauf sur téléphone (panneau en bas, rendu plus bas).
  useEffect(() => {
    const map = mapRef.current;
    const popup = popupRef.current;
    if (!ready || !map || !popup || !popupSlot) return;
    const stage = stagesRef.current.find((s) => s.id === selectedId);
    for (const [id, marker] of markers.current) {
      marker.getElement().style.zIndex = id === selectedId ? "3" : "1";
    }
    if (!stage || phone) {
      popup.remove();
      return;
    }
    // La bulle prend au plus la place libre au-dessus ou au-dessous du marqueur (MapLibre choisit le côté), sans
    // déplacer la caméra : la fiche défile à l'intérieur plutôt que de déborder de la carte.
    const fit = () => {
      const box = popupBox.current;
      if (!box) return;
      const y = map.project(stage.coordonnees).y;
      const room = Math.max(y, map.getContainer().clientHeight - y) - POPUP_OFFSET - 40;
      box.style.maxHeight = `${Math.max(140, Math.round(room))}px`;
    };
    fit();
    popup.setLngLat(stage.coordonnees).setDOMContent(popupSlot).addTo(map);
    map.on("move", fit);
    return () => {
      map.off("move", fit);
    };
  }, [ready, selectedId, phone, popupSlot]);

  // Échap ferme la fenêtre.
  useEffect(() => {
    if (selectedId === null) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onSelectRef.current(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selectedId]);

  // Caméra : seulement sur demande explicite de la page.
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map || !focus) return;
    if (focus.target === "ensemble") {
      map.fitBounds(bounds(stagesRef.current), { ...OVERVIEW, animate: !reducedMotion, duration: 1600 });
      return;
    }
    const stage = stagesRef.current.find((s) => s.id === focus.target);
    if (!stage) return;
    map.flyTo({
      center: stage.coordonnees,
      zoom: Math.max(map.getZoom(), FOCUS_ZOOM),
      pitch: 60,
      duration: reducedMotion ? 0 : 2000,
      essential: false,
      // Grand écran : l'incident descend pour laisser la place à sa bulle au-dessus. Téléphone : il monte en haut de
      // la carte, au-dessus du panneau qui s'ouvre en bas.
      offset: phone ? [0, -(map.getContainer().clientHeight / 2 - 135)] : [0, 120],
    });
  }, [ready, focus, reducedMotion, phone]);

  const selected = stages.find((s) => s.id === selectedId);
  const previous = selected ? stages.find((s) => s.id === selected.id - 1) : undefined;
  const card = selected && (
    <IncidentCard stage={selected} previous={previous} onClose={() => onSelect(null)} autoFocus />
  );

  return (
    <div className="relative h-full w-full">
      <div ref={container} className="h-full w-full" role="region" aria-label="Carte 3D d'Abidjan et de ses incidents" />
      {stages.map((stage) => {
        const slot = slots.get(stage.id);
        if (!slot) return null;
        const isSelected = selectedId === stage.id;
        return createPortal(
          <button
            type="button"
            onClick={() => onSelect(stage.id)}
            className="group flex flex-col items-center focus-visible:outline-none"
            aria-label={`Incident ${stage.id} : ${stage.entreprise}, ${stage.quartier}`}
            aria-haspopup="dialog"
            aria-expanded={isSelected}
          >
            <span
              className={`mb-1 max-w-40 truncate rounded-full px-2 py-0.5 text-xs font-semibold shadow ${
                stage.statut === "verrouillee" ? "bg-white/75 text-zinc-500" : "bg-white text-zinc-900"
              } ${
                isSelected || stage.statut === "active"
                  ? "block"
                  : stage.statut === "terminee"
                    ? "hidden sm:block"
                    : "hidden group-hover:block group-focus-visible:block"
              }`}
            >
              {stage.entreprise}
            </span>
            <span
              className={`rounded-full transition group-hover:scale-110 group-focus-visible:ring-4 group-focus-visible:ring-brand/50 ${
                isSelected ? "scale-110" : ""
              }`}
            >
              <StageBadge stage={stage} />
            </span>
            {/* Pointe de l'épingle : elle touche le sol à l'adresse exacte de l'entreprise. */}
            <span
              aria-hidden
              className={`-mt-0.5 h-0 w-0 border-x-[7px] border-t-[10px] border-x-transparent ${
                stage.statut === "terminee"
                  ? "border-t-ok"
                  : stage.statut === "active"
                    ? "border-t-[#4a5a72]"
                    : "border-t-zinc-400/80"
              }`}
            />
          </button>,
          slot,
          `etape-${stage.id}`,
        );
      })}
      {popupSlot && !phone && card && createPortal(
          <div ref={popupBox} className="w-80 max-w-full overflow-y-auto pr-1">
            {card}
          </div>,
          popupSlot,
        )}
      {phone && card && (
        <div className="absolute inset-x-0 bottom-0 z-10 max-h-[75%] overflow-y-auto rounded-t-2xl border-t border-border bg-surface p-4 shadow-2xl">
          {card}
        </div>
      )}
    </div>
  );
}
