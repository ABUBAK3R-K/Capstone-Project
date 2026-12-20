import { useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { preview } from '@/lib/preview';
import simulation from './simulation.json';
import { SafeAreaView } from 'react-native-safe-area-context';

const baseline = 0.0297;
const hybrid = 0.0516;

const predicted: Record<string, { observations: number; top: string[] }> = simulation.predictions;
const examples = preview.places.filter((p) => predicted[p.id]);
const names = new Map(examples.map((p) => [p.id, p.name]));

function NextVisit({ source }: { source?: string }) {
  const [idx, setIdx] = useState(
    Math.max(
      0,
      examples.findIndex((p) => p.id === source),
    ),
  );
  const start = examples[idx];
  const prediction = predicted[start.id];
  return (
    <>
      <Text style={s.heading}>Next POI · simulation</Text>
      <Text style={s.copy}>
        This separate experiment uses only simulated visits to {simulation.places} leisure and shopping
        locations. The model counts what came next after each stop. Place similarity breaks ties.
      </Text>
      <View style={s.card}>
        <Text style={s.eyebrow}>{source === start.id ? 'SELECTED START' : 'EXAMPLE START'}</Text>
        <Text style={[s.heading, { color: 'white' }]}>{start.name}</Text>
        <Text style={s.light}>{prediction.observations} simulated departures in training</Text>
        {prediction.top.map((id, i) => (
          <Text key={id} style={s.light}>
            {i + 1}. {names.get(id)}
          </Text>
        ))}
        <Pressable
          accessibilityRole="button"
          style={[s.button, { backgroundColor: '#FFB547', borderRadius: 12 }]}
          onPress={() => setIdx((idx + 1) % examples.length)}
        >
          <Text style={[s.link, { color: '#102B35' }]}>Try another start</Text>
        </Pressable>
      </View>
      <Text style={s.copy}>
        We trained on {simulation.training} earlier transitions and tested on {simulation.testing} later
        transitions from {simulation.users} simulated users. Recall@3 counts how often the next distinct visit
        was in the top three.
      </Text>
      {Object.entries(simulation.metrics).map(([name, values]) => (
        <View style={s.row} key={name}>
          <Text style={s.copy}>{name}</Text>
          <Text style={s.link}>{(100 * values.recall3).toFixed(2)}%</Text>
        </View>
      ))}
      <Text style={s.copy}>
        The simulator assigns preferences and random times. It does not recreate real trips. These results
        describe that simulation only.
      </Text>
    </>
  );
}

export function Research({ source }: { source?: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Pressable accessibilityRole="button" onPress={() => setOpen(true)} style={s.button}>
        <Text style={s.link}>Research</Text>
      </Pressable>
      <Modal visible={open} animationType="none" onRequestClose={() => setOpen(false)}>
        <SafeAreaView style={s.page}>
          <View style={s.row}>
            <Text style={s.kicker}>CITYGUIDE / RESEARCH</Text>
            <Pressable style={s.button} accessibilityRole="button" onPress={() => setOpen(false)}>
              <Text style={s.link}>Close</Text>
            </Pressable>
          </View>
          <ScrollView contentContainerStyle={s.content}>
            <Text accessibilityRole="header" style={s.title}>
              How do we suggest the next stop?
            </Text>
            <Text style={s.copy}>
              Choose a starting place. The model compares it with each other place, then ranks the matches. A
              new place can get suggestions before anyone visits it.
            </Text>
            <Text style={s.heading}>01 Start with place data</Text>
            <Text style={s.copy}>
              The score gives 70% weight to text similarity and 30% to proximity. At 2 km, the distance
              contribution falls from 0.30 to about 0.11.
            </Text>
            <Text style={s.heading}>02 Learn from activity</Text>
            <Text style={s.copy}>
              After five interactions at the starting place, eligible pairs can use an equal blend of place
              data and collaborative similarity. Without a learned match, the place score stands on its own.
            </Text>
            <View style={s.card}>
              <Text style={s.eyebrow}>PAPER RESULTS / SIMULATION</Text>
              <Text style={s.figure}>{(hybrid / baseline).toFixed(2)}×</Text>
              <Text style={s.light}>Precision at 10 relative to the place-only baseline</Text>
              {(
                [
                  ['Place data', baseline],
                  ['Tuned hybrid', hybrid],
                ] as const
              ).map(([label, n]) => (
                <View key={label} style={{ gap: 7 }}>
                  <View style={s.row}>
                    <Text style={s.light}>{label}</Text>
                    <Text style={s.light}>{n.toFixed(4)}</Text>
                  </View>
                  <View style={s.track}>
                    <View
                      style={{
                        height: 10,
                        width: `${(100 * n) / 0.06}%`,
                        backgroundColor: n === hybrid ? '#FFB547' : '#A2DBD2',
                      }}
                    />
                  </View>
                </View>
              ))}
              <Text style={s.light}>300 places · 80 simulated people · 90 days · seed 42</Text>
            </View>
            <Text style={s.copy}>
              Precision at 10 measures how many of the ten suggestions matched activity in a later test
              period. These figures come from the paper. They do not measure accuracy for visitors in Bhatkal.
            </Text>
            <NextVisit key={source} source={source} />
            <Text style={s.heading}>Can we predict a real visit?</Text>
            <Text style={s.copy}>
              A related place can be a good suggestion even if the visitor goes elsewhere first. Testing the
              very next stop requires ordered, consented visits. Browsing and saving do not establish a visit.
            </Text>
            <Text style={s.copy}>
              In Research demo, tap Compare to see which ranks change with synthetic activity and which stay
              the same.
            </Text>
          </ScrollView>
        </SafeAreaView>
      </Modal>
    </>
  );
}

const s = StyleSheet.create({
  page: { flex: 1, paddingHorizontal: 20, backgroundColor: '#FAF9F5' },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap' },
  button: { minHeight: 48, justifyContent: 'center', paddingHorizontal: 10 },
  link: { color: '#006D68', fontSize: 16, fontWeight: '700' },
  kicker: { color: '#006D68', fontWeight: '700', letterSpacing: 1 },
  content: { gap: 14, paddingVertical: 18, paddingBottom: 48 },
  title: { fontSize: 32, fontFamily: 'Figtree_600SemiBold', color: '#102B35' },
  heading: { fontSize: 20, fontFamily: 'Figtree_600SemiBold', marginTop: 8, color: '#102B35' },
  copy: { color: '#254550', fontFamily: 'Figtree_400Regular', fontSize: 17, lineHeight: 25 },
  card: { backgroundColor: '#103C40', borderRadius: 22, padding: 20, gap: 14 },
  eyebrow: { color: '#BBE7DB', fontSize: 13, fontWeight: '700' },
  figure: { color: '#FFB547', fontSize: 48, fontWeight: '700' },
  light: { fontSize: 16, color: 'white', lineHeight: 23 },
  track: { height: 10, borderRadius: 6, overflow: 'hidden', backgroundColor: '#34595D' },
});
