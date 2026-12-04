// Adds Firebase (push notifications) only when mobile/google-services.json exists, so a build without it still works.
// The file comes from the Firebase console (docs/PUSH_SETUP.md) and is not committed.
const fs = require('fs');
const path = require('path');

module.exports = ({ config }) => {
  const firebase = fs.existsSync(path.join(__dirname, 'google-services.json'));
  return {
    ...config,
    android: { ...config.android, ...(firebase ? { googleServicesFile: './google-services.json' } : {}) },
  };
};
