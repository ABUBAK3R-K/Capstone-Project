import { useEffect, useRef, useState } from 'react';
import { Alert, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useNavigation, useRoute, type RouteProp } from '@react-navigation/native';
import { useQuery } from '@tanstack/react-query';
import { PlaceImage } from '@/features/home/components/PlaceImage';
import { useAuth } from '@/providers/AuthProvider';
import { useLocation } from '@/providers/LocationProvider';
import { useNearbyPlaces, useSearchPlaces, useMarkPlace, usePlaceMarks } from '@/hooks/usePlaces';
import { useDebouncedValue } from '@/hooks/useDebouncedValue';
import { fetchSimilarPlaces } from '@/lib/recommendations';
import { hasRecommendationService, env } from '@/lib/env';
import { FALLBACK_CENTER, distanceMeters } from '@/lib/geo';
import type { TabParamList } from '@/navigation/types';
import type { Place } from '@/types/place';
import { pageOfStops, visibleStops, type Result, type Stop } from '@/lib/stops';
import { preview, previewResults } from '@/lib/preview';
import { Research } from './Research';
import { StopMap } from './StopMap';
import replay from './replay.json';

type Snapshot = Record<string, { recommendations: Result[] }>;

const cold: Snapshot = replay.cold;
const warm: Snapshot = replay.warm;

function Action({ label, run, selected = false }: { label: string; run: () => void; selected?: boolean }) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected }}
      onPress={run}
      style={[s.action, selected && s.selected]}
    >
      <Text style={[s.label, selected && { color: 'white' }]}>{label}</Text>
    </Pressable>
  );
}

export function DemoScreen() {
  return <Explore demo />;
}
export function MapScreen() {
  return <Explore demo={false} />;
}

export function CataloguePreview() {
  return <Explore demo catalogue />;
}

function Explore({ demo, catalogue = false }: { demo: boolean; catalogue?: boolean }) {
  const nav = useNavigation();
  const route = useRoute<RouteProp<TabParamList, 'Map'>>();
  const { user } = useAuth();
  const location = useLocation();
  const center = demo ? FALLBACK_CENTER : location.center;
  const [trail, setTrail] = useState<Place[]>(demo && !catalogue ? [replay.places[0]] : []);
  const start = trail[trail.length - 1];
  const [active, setActive] = useState('');
  const [why, setWhy] = useState('');
  const [filter, setFilter] = useState('');
  const [page, setPage] = useState(0);
  const [text, setText] = useState('');
  const [list, setList] = useState(false);
  const [failed, setFailed] = useState(false);
  const [compare, setCompare] = useState(false);
  const scroll = useRef<React.ElementRef<typeof ScrollView>>(null);
  const offsets = useRef<Record<string, number>>({});
  const delayed = useDebouncedValue(text.trim(), 250);
  const term = text.trim() ? delayed : '';
  const searching = term.length >= 2;
  const nearby = useNearbyPlaces(center, { enabled: !demo && !start && !searching });
  const search = useSearchPlaces(term, center, !demo && !start);
  const ranked = useQuery({
    queryKey: ['next', start?.id],
    enabled: !!start && !demo && hasRecommendationService,
    queryFn: () => fetchSimilarPlaces(start.id, 50),
    retry: 1,
    staleTime: 60000,
  });
  const query = start ? ranked : searching ? search : nearby;
  const results: Result[] = !start
    ? []
    : demo
      ? catalogue
        ? previewResults(start.id)
        : (compare ? warm : cold)[start.id].recommendations
      : (ranked.data ?? []);
  let all: Stop[] = start
    ? results.map((r, i) => ({ ...r, id: r.place_id, source: null, result: { ...r, rank: r.rank ?? i + 1 } }))
    : demo
      ? catalogue
        ? preview.places
        : replay.places
      : searching
        ? search.isPlaceholderData
          ? []
          : (search.data ?? [])
        : (nearby.data ?? []);
  const linked = route.params?.focusPlace;
  if (!start && !demo && !term && linked && linked.id === active && !all.some((p) => p.id === active)) {
    // Avoid mutating the React Query cache.
    all = [linked, ...all];
  }

  const options = [...new Set(all.map((p) => p.category))];
  const stops = visibleStops(all, start, filter, term, !demo && !start && searching);
  const chosen = stops.find((p) => p.id === active);
  const cards = pageOfStops(stops,page,active);
  function turn(to: number) {
    setActive('');
    setPage(to);
    scroll.current?.scrollTo({y:0,animated:false});
  }
  const marks = usePlaceMarks(demo ? undefined : user?.id, chosen?.id ?? '');
  const mark = useMarkPlace(user?.id, chosen?.id ?? '');
  function focus(id: string) {
    setActive(id);
    scroll.current?.scrollTo({ y: offsets.current[id] ?? 0, animated: false });
  }
  function clear() {
    setPage(0);
    setFilter('');
    setText('');
    setActive('');
    setWhy('');
    scroll.current?.scrollTo({ y: 0 });
  }
  function change(next: Place[]) {
    clear();
    setTrail(next);
  }
  useEffect(() => {
    if (demo) return;
    if (route.params?.category) setFilter(route.params.category);
    if (route.params?.focusPlaceId) {
      change([]);
      setActive(route.params.focusPlaceId);
    }
  }, [route.params]);
  useEffect(() => {
    if (!start && chosen) scroll.current?.scrollTo({ y: offsets.current[chosen.id] ?? 0, animated: false });
  }, [chosen?.id, start]);
  const pins = stops.map((p) => ({
    lat: p.lat,
    lng: p.lng,
    id: p.id,
    name: p.name,
    label: p.result ? String(p.result.rank) : '',
  }));
  if (start) pins.unshift({ lat: start.lat, lng: start.lng, id: start.id, name: start.name, label: 'Start' });
  const busy = !demo && !chosen && (query.isLoading || (!start && searching && search.isPlaceholderData));
  const broken = !demo && !chosen && query.isError;
  return (
    <SafeAreaView style={s.page} edges={['top']}>
      <View style={s.row}>
        {demo ? (
          <Action label="Exit" run={() => nav.goBack()} />
        ) : (
          !start && (
            <Action
              label={
                distanceMeters(center, FALLBACK_CENTER) < 3000
                  ? 'Bhatkal'
                  : center.lat === 12.9716
                    ? 'Bengaluru'
                    : 'Area'
              }
              run={() =>
                Alert.alert('Choose area', 'Long press the map for a custom centre.', [
                  {
                    text: 'Bhatkal',
                    onPress: () => location.override(FALLBACK_CENTER.lat, FALLBACK_CENTER.lng),
                  },
                  { text: 'Bengaluru', onPress: () => location.override(12.9716, 77.5946) },
                  { text: 'Use my location', onPress: location.retry },
                ])
              }
            />
          )
        )}
        <TextInput
          style={s.input}
          accessibilityLabel="Search places"
          placeholder={start ? 'Filter stops' : 'Search places'}
          value={text}
          onChangeText={(value) => {
            setPage(0);
            setText(value);
            setActive('');
          }}
        />
        <Action label={list ? 'Map' : 'List'} run={() => setList(!list)} />
      </View>
      <ScrollView
        horizontal
        style={s.bar}
        keyboardShouldPersistTaps="handled"
        showsHorizontalScrollIndicator={false}
      >
        {demo && <Research source={catalogue ? start?.id : undefined} />}
        {start && (
          <>
            <Action
              label="Reset"
              run={() => {
                change(demo && !catalogue ? [replay.places[0]] : []);
                setCompare(false);
                setList(false);
              }}
            />
            {trail.length > 1 && <Action label="Undo" run={() => change(trail.slice(0, -1))} />}
            {demo && !catalogue && (
              <Action
                label="Compare"
                selected={compare}
                run={() => {
                  clear();
                  setCompare(!compare);
                }}
              />
            )}
          </>
        )}
        {!start && !demo && (
          <Action
            label={location.isResolving ? 'Locating…' : 'Use my location'}
            run={() => {
              clear();
              location.retry();
            }}
          />
        )}
        <Action label="All" selected={!filter} run={clear} />
        {options.map((c) => (
          <Action
            key={c}
            label={c}
            selected={filter === c}
            run={() => {
              clear();
              setFilter(c);
            }}
          />
        ))}
      </ScrollView>
      {!list && !failed && (
        <View style={{ flex: 1 }}>
          <StopMap
            pins={pins}
            center={center}
            active={active}
            phone={demo || location.isResolving || location.isFallback ? null : location.coords}
            fit={!!start || searching || !!chosen}
            select={(id) => {
              if (id !== start?.id) focus(id);
            }}
            move={(point) => {
              if (!demo && !start) {
                clear();
                location.override(point.lat, point.lng);
              }
            }}
            fail={() => setFailed(true)}
          />
        </View>
      )}
      {failed && !list && <Action label="Map unavailable · Retry tiles" run={() => setFailed(false)} />}
      <Text style={s.credit} onPress={() => void Linking.openURL('https://www.openstreetmap.org/copyright')}>
        {env.mapAttribution || '© OpenStreetMap contributors'}
        {demo && !catalogue ? ' · ODbL' : ''}
      </Text>
      <View style={[s.sheet, { flex: list || failed ? 1 : 1.25 }]}>
        <Text style={s.heading}>
          {start ? 'Suggested next stops · filtered' : 'Choose on map or from the list'}
        </Text>
        {!!start && (
          <Text numberOfLines={2} style={s.trail}>
            {trail
              .slice(-3)
              .map((p) => p.name)
              .join('  →  ')}
          </Text>
        )}
        {catalogue && (
          <Text style={s.note}>
            Bhatkal taluk · {preview.places.length} unverified candidates · Overture Maps Foundation
            <Text
              accessibilityRole="button"
              onPress={() => Alert.alert('Data licence', preview.licence)}
              style={{ textDecorationLine: 'underline' }}
            >
              {' '}
              · Licence
            </Text>
          </Text>
        )}
        {demo && !catalogue && (
          <Text style={s.note}>
            Bhatkal demo · Offline replay {replay.generated.slice(0, 10)} · OSM candidates · Synthetic
            activity
          </Text>
        )}
        <ScrollView
          ref={scroll}
          keyboardShouldPersistTaps="handled"
          contentContainerStyle={{ paddingBottom: 28 }}
          onMomentumScrollEnd={(e) => {
            if (!start) return;
            const y = e.nativeEvent.contentOffset.y;
            const top = stops.filter((p) => offsets.current[p.id] <= y + 30).pop();
            if (top) setActive(top.id);
          }}
        >
          {demo && compare && start && (
            <Text style={s.body}>
              Full ranks · cold → synthetic activity · ALS with 16 factors and 0.10 regularization. Eligible
              pairs use a 0.5 blend.
            </Text>
          )}
          {busy ? (
            <Text>{start ? 'Finding suggestions… The service can take a minute to wake up.' : 'Loading places…'}</Text>
          ) : broken ? (
            <Action label="Connection failed · Retry" run={() => void query.refetch()} />
          ) : (
            !stops.length && (
              <>
                <Text style={s.body}>
                  {start && !demo && !hasRecommendationService
                    ? 'Recommendation service is not configured.'
                    : 'No matching stops here.'}
                </Text>
                <Action label="Clear filters" run={clear} />
              </>
            )
          )}
          {cards.items.map((p) => {
            const r = p.result;
            const selected = active === p.id;
            const before =
              demo && !catalogue && start
                ? cold[start.id].recommendations.find((a) => a.place_id === p.id)
                : undefined;
            return (
              <View
                key={p.id}
                onLayout={(e) => {
                  offsets.current[p.id] = e.nativeEvent.layout.y;
                  if (selected && !start) scroll.current?.scrollTo({y:e.nativeEvent.layout.y,animated:false});
                }}
                style={[s.card, selected && { borderColor: '#006D68' }]}
              >
                <Pressable
                  accessibilityRole="button"
                  style={s.row}
                  onPress={() => (selected && !start ? setActive('') : focus(p.id))}
                >
                  {r ? (
                    <Text style={s.rank}>{r.rank}</Text>
                  ) : (
                    <PlaceImage category={p.category} uri={p.images?.[0]} height={50} style={{ width: 50 }} />
                  )}
                  <View style={{ flex: 1 }}>
                    <Text style={s.name}>{p.name}</Text>
                    <Text style={s.body}>
                      {p.category}
                      {r
                        ? ' · ' +
                          (r.distance_m ?? Math.round(distanceMeters(start, p))) +
                          ' m straight line from start'
                        : ''}
                    </Text>
                  </View>
                </Pressable>
                {before && compare && r && (
                  <Text style={s.body}>
                    #{before.rank} {before.scoring_path} {before.similarity_score} → #
                    {warm[start.id].recommendations.find((a) => a.place_id === p.id)?.rank} {r.scoring_path}{' '}
                    {r.similarity_score}
                  </Text>
                )}
                {why === p.id && r && (
                  <Text style={s.body}>
                    {r.scoring_path
                      ? 'The model compares place metadata and straight-line distance.' +
                        (r.scoring_path === 'blended'
                          ? ' This pair also used interaction data.'
                          : ' This pair used only place data and distance.')
                      : 'The service supplied no scoring details for this result.'}
                  </Text>
                )}
                {(selected || r) && (
                  <ScrollView horizontal keyboardShouldPersistTaps="handled">
                    <Action
                      selected
                      label={r ? 'Continue from here' : 'Start here'}
                      run={() => change([...trail, p])}
                    />
                    {r && (
                      <Action
                        label="Why this place?"
                        run={() => {
                          setActive(p.id);
                          setWhy(why === p.id ? '' : p.id);
                        }}
                      />
                    )}
                    {!demo && (
                      <>
                        <Action label="Details" run={() => nav.navigate('PlaceDetail', { place: p })} />
                        {selected && user && (
                          <Action
                            label={marks.data?.saved ? 'Saved' : 'Save'}
                            run={() => {
                              if (!mark.isPending && !marks.data?.saved)
                                mark.mutate('favorite', {
                                  onError: () => Alert.alert('Could not save. Try again.'),
                                });
                            }}
                          />
                        )}
                        <Action
                          label="Directions"
                          run={() =>
                            void Linking.openURL(
                              'https://www.google.com/maps/dir/?api=1&destination=' + p.lat + ',' + p.lng,
                            )
                          }
                        />
                      </>
                    )}
                  </ScrollView>
                )}
              </View>
            );
          })}
          {cards.count > 1 && <View style={[s.row,{justifyContent:'space-between',flexWrap:'wrap'}]}>
            {cards.current>0 && <Action label="Previous" run={()=>turn(cards.current-1)} />}
            <Text style={s.body}>{cards.current+1} / {cards.count}</Text>
            {cards.current+1<cards.count && <Action label="Next" run={()=>turn(cards.current+1)} />}
          </View>}
        </ScrollView>
      </View>
    </SafeAreaView>
  );
}

const s = StyleSheet.create({
  page: { flex: 1, backgroundColor: '#FAF9F5', paddingTop: 4 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 52, paddingHorizontal: 8 },
  input: {
    flex: 1,
    minHeight: 48,
    fontSize: 16,
    backgroundColor: 'white',
    borderRadius: 16,
    paddingHorizontal: 14,
  },
  bar: { flexGrow: 0, minHeight: 52, maxHeight: 64, paddingLeft: 6 },
  action: {
    minHeight: 48,
    paddingHorizontal: 12,
    justifyContent: 'center',
    borderRadius: 18,
    marginRight: 4,
  },
  selected: { backgroundColor: '#006D68' },
  label: { fontFamily: 'Figtree_600SemiBold', fontSize: 16, color: '#006D68' },
  sheet: { paddingHorizontal: 14, paddingTop: 8 },
  heading: { fontFamily: 'Figtree_600SemiBold', fontSize: 22, color: '#102B35' },
  trail: {
    backgroundColor: '#FFB547',
    padding: 6,
    color: '#102B35',
    fontSize: 16,
    borderRadius: 8,
    marginVertical: 4,
  },
  note: { fontSize: 13, color: '#37565B' },
  body: { fontFamily: 'Figtree_400Regular', fontSize: 16, color: '#34535B', paddingVertical: 4 },
  name: { fontFamily: 'Figtree_600SemiBold', fontSize: 19, color: '#102B35' },
  rank: {
    backgroundColor: '#006D68',
    borderRadius: 16,
    color: 'white',
    textAlign: 'center',
    minWidth: 32,
    lineHeight: 32,
    fontSize: 17,
  },
  credit: { textAlign: 'right', fontSize: 12, color: '#34535B', paddingRight: 8 },
  card: {
    backgroundColor: 'white',
    padding: 10,
    borderRadius: 18,
    borderWidth: 2,
    borderColor: '#E3EBE8',
    marginTop: 8,
  },
});
