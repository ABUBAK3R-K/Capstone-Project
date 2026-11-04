module.exports = {
  preset: 'jest-expo',
  moduleNameMapper: {
    '^@/(.*)$': '<rootDir>/src/$1',
    '^react-native/setup-env$': '<rootDir>/src/lib/__tests__/setup-env.mock.js',
    '^react-native/react-private-interface$': '<rootDir>/src/lib/__tests__/setup-env.mock.js',
  },
  testMatch: ['<rootDir>/src/**/__tests__/**/*.test.ts?(x)'],
};
