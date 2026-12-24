// Kestrel settings: app name, version, catalog repository and price.
// The catalog is read from games.json on this repository.
window.KESTREL_CONFIG = {
  name: "Kestrel",
  tagline: "Mod shelf",
  version: "2.1.2",
  repo: "ItsThatDevMain/Kestral",
  branch: "main",
  // One-time price of the app in US dollars, shown on the website.
  price: 5,
  // Cash App $cashtag that receives the payment (with or without the $).
  // The website builds the pay link https://cash.app/$<cashtag>/<price> so the
  // amount is filled in. Leave it empty to hide the pay button.
  cashApp: "xlyons2005",
  // Optional Cash App payment link (Cash App > Request > Share link). If it is
  // set, the website uses it as-is instead of the $cashtag link.
  cashUrl: "",
  // Optional Kestrel license server (kestrel/backend, runs on PythonAnywhere).
  // Leave it empty to stay fully offline. Example: "https://YOURNAME.pythonanywhere.com"
  // With a URL set, "Activate key" also records the key on the server and the
  // System > License panel shows the server state.
  backendUrl: ""
};
