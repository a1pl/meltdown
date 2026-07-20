// runs odiff for python (via jspybridge); python does everything else

const { ODiffServer } = require("odiff-bin");

// shared server so we dont respawn per compare
let server = null;
const srv = () => (server ??= new ODiffServer());

const compareImages = (a, b, diff, options) =>
  srv().compare(a, b, diff, { noFailOnFsErrors: true, ...options });

const stop = () => { server?.stop(); server = null; };

module.exports = { compareImages, stop };
