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
