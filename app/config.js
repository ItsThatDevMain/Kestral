// Kestrel settings: app name, version, catalog repository and price.
// The catalog is read from games.json on this repository.
window.KESTREL_CONFIG = {
  name: "Kestrel",
  tagline: "Mod shelf",
  version: "2.0.0",
  repo: "CKestral/Kestral",
  branch: "main",
  // One-time price of the app in US dollars, shown on the website.
  price: 5,
  // Polar checkout link for the $5 product. With a link set, the website shows
  // "Buy Kestrel - $5" instead of a free APK download.
  buyUrl: ""
};
