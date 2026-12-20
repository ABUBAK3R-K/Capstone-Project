import type { Place, SimilarPlace } from '@/types/place';

export type Result = Omit<SimilarPlace, 'similarity_score'> & { similarity_score?: number } & {
  rank?: number;
  distance_m?: number;
  scoring_path?: string;
};
export type Stop = Place & { result?: Result };

export function visibleStops(
  all: Stop[],
  start: Place | undefined,
  filter: string,
  term: string,
  serverSearch: boolean,
) {
  const filtered = all.filter((p) => {
    if (filter && p.category !== filter) return false;
    if (
      start &&
      !filter &&
      !term &&
      /religious|worship|health|hospital|clinic|pharmacy|public services|learning|transport|^services\b|mosque|temple|church|bank|fuel/i.test(
        p.category + ' ' + (p.subcategory ?? ''),
      )
    )
      return false;
    return (
      serverSearch || [p.name, p.category, p.subcategory].join(' ').toLowerCase().includes(term.toLowerCase())
    );
  });
  return start
    ? filtered.slice(0, 3).map((p, index) => ({
        ...p,
        result: p.result && { ...p.result, rank: index + 1 },
      }))
    : filtered;
}

// Keep the complete pin set, but only mount a page of native views at once.
export function pageOfStops(stops: Stop[], page: number, active?: string) {
  const size = 12;
  const count = Math.max(1, Math.ceil(stops.length / size));
  const selected = active ? stops.findIndex(stop => stop.id === active) : -1;
  const current = selected >= 0 ? Math.floor(selected / size) : Math.min(page, count - 1);
  return {current,count,items:stops.slice(current * size,(current+1) * size)};
}
