import { ScrollView, Pressable, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useNavigation } from '@react-navigation/native';
import { useQuery } from '@tanstack/react-query';
import { useAuth } from '@/providers/AuthProvider';
import { supabase } from '@/lib/supabase';
import { parsePostgisPoint } from '@/lib/geo';
import type { Place } from '@/types/place';

export function SavedScreen() {
  const { user } = useAuth();
  const nav = useNavigation();
  const query = useQuery({
    queryKey: ['saved', user?.id],
    enabled: !!user,
    queryFn: async () => {
      const { data, error } = await supabase
        .from('interactions')
        .select('places(*)')
        .eq('user_id', user!.id)
        .eq('interaction_type', 'favorite')
        .order('created_at', { ascending: false });
      if (error) throw error;
      const places = new Map<string, Place>();
      for (const item of data ?? []) {
        const p = item.places as unknown as Place & { location: string };
        const point = p && parsePostgisPoint(p.location);
        if (point) places.set(p.id, { ...p, ...point });
      }
      return [...places.values()];
    },
  });
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: '#FAF9F5' }}>
      <ScrollView contentContainerStyle={{ padding: 22, gap: 14 }}>
        <Text style={{ fontSize: 32, fontWeight: '700', color: '#102B35' }}>Saved</Text>
        {!user ? (
          <Text>Sign in to keep your favourite places.</Text>
        ) : query.isError ? (
          <Pressable onPress={() => void query.refetch()}>
            <Text>Could not load places. Retry</Text>
          </Pressable>
        ) : (
          !query.data?.length && (
            <Text>{query.isLoading ? 'Loading?' : 'Save a stop in Explore to find it here.'}</Text>
          )
        )}
        {query.data?.map((place) => (
          <Pressable
            key={place.id}
            accessibilityRole="button"
            style={{ backgroundColor: 'white', padding: 18, borderRadius: 16 }}
            onPress={() => nav.navigate('PlaceDetail', { place })}
          >
            <Text style={{ fontSize: 19, color: '#006D68', fontWeight: '600' }}>{place.name}</Text>
            <Text>{place.category}</Text>
          </Pressable>
        ))}
      </ScrollView>
    </SafeAreaView>
  );
}
