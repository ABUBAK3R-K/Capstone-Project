import type { ExpoConfig } from 'expo/config';

/**
 * Runtime configuration is read from EXPO_PUBLIC_* env vars (see .env.example),
 * which Expo inlines into the bundle automatically. Anything genuinely secret
 * must not live here — the anon key is safe because RLS is what protects data.
 */
if (['preview', 'standalone', 'production'].includes(process.env.EAS_BUILD_PROFILE || '')) {
  const url = process.env.EXPO_PUBLIC_RECOMMENDATIONS_URL;
  if (!url) throw new Error('Set EXPO_PUBLIC_RECOMMENDATIONS_URL before building a connected app');
  const endpoint = new URL(url);
  if (endpoint.protocol !== 'https:' || /^(localhost|127\.|10\.|192\.168\.)/.test(endpoint.hostname)) {
    throw new Error('A reachable HTTPS recommendation service is required');
  }
}

const config: ExpoConfig = {
  name: 'CityGuide',
  slug: 'abubaker',
  owner: 'abubak3rs-team',
  extra: { eas: { projectId: 'ba8adf65-6cce-4ec4-988f-4f73b5fba1ca' } },
  version: '1.0.2',
  icon: './assets/cityguide.png',
  orientation: 'portrait',
  scheme: 'cityguide',
  userInterfaceStyle: 'light',
  ios: {
    supportsTablet: true,
    bundleIdentifier: 'com.cityguide.app',
    infoPlist: {
      NSLocationWhenInUseUsageDescription:
        'CityGuide uses your location to show places and civic issues near you.',
      NSCameraUsageDescription:
        'CityGuide uses the camera so you can photograph a civic issue when reporting it.',
      NSPhotoLibraryUsageDescription:
        'CityGuide needs photo access so you can attach an existing picture to a report.',
    },
  },
  android: {
    package: 'com.cityguide.app',
    versionCode: 3,
    adaptiveIcon: {
      foregroundImage: './assets/foreground.png',
      backgroundColor: '#073f40',
    },
    permissions: [
      'ACCESS_COARSE_LOCATION',
      'ACCESS_FINE_LOCATION',
      'CAMERA',
      'READ_EXTERNAL_STORAGE',
    ],
  },
  plugins: [
    "./withAndroidRelease.js",
    [
      'expo-location',
      {
        locationWhenInUsePermission:
          'CityGuide uses your location to show places and civic issues near you.',
      },
    ],
    [
      'expo-image-picker',
      {
        photosPermission:
          'CityGuide needs photo access so you can attach an existing picture to a report.',
        cameraPermission:
          'CityGuide uses the camera so you can photograph a civic issue when reporting it.',
      },
    ],
    'expo-font',
    'expo-status-bar',
    [
      'expo-splash-screen',
      {
        resizeMode: 'contain',
        image: './assets/foreground.png',
        imageWidth: 148,
        backgroundColor: '#073f40',
      },
    ],
  ],
  experiments: {
    typedRoutes: false,
  },
};

export default config;
