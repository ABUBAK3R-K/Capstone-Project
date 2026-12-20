import simulation from '../../features/map/simulation.json';
import { preview, previewResults } from '../preview';
import { visibleStops } from '../stops';
import replay from '../../features/map/replay.json';

test('all review starts have local suggestions, with stable joins and no self links', () => {
  const ids = new Set(preview.places.map((p) => p.id));
  expect(ids.size).toBe(preview.places.length);
  expect(ids.size).toBe(200);
  for (const [source, prediction] of Object.entries(simulation.predictions)) {
    expect(ids.has(source)).toBe(true);
    expect(new Set(prediction.top).size).toBe(3);
    expect(prediction.top.every((id) => ids.has(id) && id !== source)).toBe(true);
  }
  expect(previewResults('unknown')).toEqual([]);
  for (const source of preview.places) {
    const targets = previewResults(source.id);
    expect(targets).toHaveLength(preview.places.length - 1);
    expect(new Set(targets.map((p) => p.place_id)).size).toBe(preview.places.length - 1);
    expect(
      targets.every(
        (p) =>
          ids.has(p.place_id) &&
          p.place_id !== source.id &&
          Number.isFinite(p.distance_m) &&
          p.scoring_path === 'content_only',
      ),
    ).toBe(true);
    const stops = visibleStops(
      targets.map((r) => ({ ...r, id: r.place_id, source: null, result: r })),
      source,
      '',
      '',
      false,
    );
    expect(stops).toHaveLength(3);
  }
});
test('research replay uses the paper settings and includes target fallback', () => {
  const first = Object.values(replay.warm)[0];
  expect(first.model).toMatchObject({
    collaborative_backend: 'implicit_als',
    configured_als: { factors: 16, regularization: 0.1 },
    blend: 0.5,
  });
  expect(new Set(first.recommendations.map((p) => p.scoring_path))).toEqual(
    new Set(['content_only', 'blended']),
  );
});
