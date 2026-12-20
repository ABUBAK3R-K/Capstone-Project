import 'react-native-url-polyfill/auto';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { createClient } from '@supabase/supabase-js';

import { env } from './env';

export const supabase = createClient(env.supabaseUrl, env.supabaseAnonKey, {
  auth: {
    storage: AsyncStorage,
    autoRefreshToken: !env.evaluator,
    persistSession: !env.evaluator,
    // React Native has no URL bar, so there is no callback fragment to detect.
    detectSessionInUrl: false,
  },
});
