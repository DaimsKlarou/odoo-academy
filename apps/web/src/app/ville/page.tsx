"use client";

import { useEffect, useState } from "react";
import { CityMap, type CityLab } from "@/components/city-map";
import { RequireAuth } from "@/components/require-auth";
import { api, type Lab } from "@/lib/api";

/** Ville d'Abidjan : un quartier par module, les labs en épingles colorées (urgent, incident, projet, résolu). */
function City() {
  const [labs, setLabs] = useState<CityLab[]>([]);
  const [solved, setSolved] = useState<Set<string>>(new Set());

  useEffect(() => {
    api<Lab[]>("/labs").then((all) =>
      setLabs(
        all.map((l) => ({ id: l.id, module: l.module, titre: l.titre, priorite: l.ticket.priorite as CityLab["priorite"], xp: l.xp })),
      ),
    );
    api<{ medailles: { lab: string }[] }>("/vitrine").then((v) => setSolved(new Set(v.medailles.map((m) => m.lab))));
  }, []);

  return <CityMap labs={labs} solved={solved} />;
}

export default function VillePage() {
  return (
    <RequireAuth>
      <City />
    </RequireAuth>
  );
}
