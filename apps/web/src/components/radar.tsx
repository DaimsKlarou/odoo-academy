/**
 * Radar de compétences en SVG : un axe par domaine (0 à 100 % des leçons validées). Rendu React pur.
 * Appelé par app/campus/page.tsx avec les données de GET /academie/radar.
 */
export type RadarAxis = { code: string; label: string; pourcentage: number; validees: number; total: number };

const SIZE = 320;
const CENTER = SIZE / 2;
const RADIUS = 104;
/** Place réservée aux libellés, à gauche et à droite. */
const MARGIN = 30;

function point(index: number, count: number, ratio: number): [number, number] {
  const angle = -Math.PI / 2 + (2 * Math.PI * index) / count;
  return [CENTER + Math.cos(angle) * RADIUS * ratio, CENTER + Math.sin(angle) * RADIUS * ratio];
}

export function Radar({ axes }: { axes: RadarAxis[] }) {
  const count = axes.length;
  const polygon = (ratio: (axis: RadarAxis) => number) =>
    axes.map((axis, i) => point(i, count, ratio(axis)).join(",")).join(" ");
  return (
    <svg
      viewBox={`${-MARGIN} 0 ${SIZE + 2 * MARGIN} ${SIZE}`}
      className="mx-auto w-full max-w-xs"
      role="img"
      aria-label={`Radar de compétences : ${axes.map((a) => `${a.label} ${a.pourcentage} %`).join(", ")}`}
    >
      {[0.25, 0.5, 0.75, 1].map((ring) => (
        <polygon key={ring} points={polygon(() => ring)} fill="none" stroke="var(--border)" strokeWidth="1" />
      ))}
      {axes.map((axis, i) => {
        const [x, y] = point(i, count, 1);
        return <line key={axis.code} x1={CENTER} y1={CENTER} x2={x} y2={y} stroke="var(--border)" />;
      })}
      <polygon
        points={polygon((a) => Math.max(a.pourcentage / 100, 0.04))}
        fill="var(--brand)"
        fillOpacity="0.28"
        stroke="var(--brand)"
        strokeWidth="2"
      />
      {axes.map((axis, i) => {
        const [px, py] = point(i, count, Math.max(axis.pourcentage / 100, 0.04));
        const [lx, ly] = point(i, count, 1.28);
        return (
          <g key={axis.code}>
            <circle cx={px} cy={py} r="3.5" fill="var(--teal)" />
            <text x={lx} y={ly} textAnchor="middle" dominantBaseline="middle" fontSize="11" fill="var(--muted)">
              <tspan x={lx} dy="-0.6em">
                {axis.label}
              </tspan>
              <tspan x={lx} dy="1.2em">
                {axis.pourcentage} %
              </tspan>
            </text>
          </g>
        );
      })}
    </svg>
  );
}
