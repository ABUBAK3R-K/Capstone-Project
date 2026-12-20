import { pageOfStops, visibleStops, type Stop } from '../stops';
import replay from '../../features/map/replay.json';

const start = replay.places[0];
const results = replay.cold[start.id as keyof typeof replay.cold].recommendations;
const all: Stop[] = results.map((r) => ({ ...r, id: r.place_id, result: r, source: null }));

test('leisure suggestions preserve order, number filtered pins and keep source scores intact', () => {
  const stops = visibleStops(all, start, '', '', false);
  expect(stops.map((p) => p.result?.rank)).toEqual([1, 2, 3]);
  expect(stops.map((p) => p.category)).toEqual(['Lodging', 'Food', 'Shops']);
  expect(results[1].category).toBe('Services');
  expect(results[2].rank).toBe(3);
});
test('narrow filters never fill missing positions', () => {
  expect(visibleStops(all, start, 'Services', '', false)).toHaveLength(1);
  expect(visibleStops(all, start, 'Food', 'missing', false)).toEqual([]);
  expect(visibleStops(all, start, '', 'mamu', false)).toHaveLength(1);
  expect(visibleStops(all, undefined, '', '', false)).toHaveLength(all.length);
});
test('every continuation can be replayed from either snapshot without a live request', () => {
  for (const snapshot of [replay.cold, replay.warm]) {
    for (const [source, response] of Object.entries(snapshot)) {
      expect(response.place_id).toBe(source);
      for (const target of response.recommendations) {
        expect(target.place_id).not.toBe(source);
        expect(Object.keys(snapshot)).toContain(target.place_id);
      }
    }
  }
});

test('all pins remain accessible without mounting 200 cards on every keystroke',()=>{
 const stops = Array.from({length:200},(_,i)=>({...all[0],id:String(i)}));
 expect(pageOfStops(stops,0).items).toHaveLength(12);
 expect(pageOfStops(stops,0,'199').current).toBe(16);
 expect(pageOfStops(stops,16).items).toHaveLength(8);
 expect(pageOfStops(stops.slice(0,1),16).current).toBe(0);
 expect(Array.from({length:17},(_,i)=>pageOfStops(stops,i).items).flat()).toEqual(stops);
});
