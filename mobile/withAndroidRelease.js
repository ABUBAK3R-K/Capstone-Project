const { withGradleProperties } = require("expo/config-plugins");

// The SDK 58 template enables R8 by default. WorkManager must be able to
// construct Room's generated database before React Native starts.
module.exports = (config) =>
  withGradleProperties(config, (mod) => {
    for (const key of [
      "android.enableMinifyInReleaseBuilds",
      "android.enableShrinkResourcesInReleaseBuilds",
    ]) {
      mod.modResults = mod.modResults.filter((entry) => entry.key !== key);
      mod.modResults.push({ type: "property", key, value: "false" });
    }
    return mod;
  });
