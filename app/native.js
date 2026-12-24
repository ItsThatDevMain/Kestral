// Kestrel bridge: turns the Android "KestrelNative" object into Promise calls.
// On the website and in the Python preview there is no KestrelNative object, so
// this file does nothing and the UI falls back to its built-in simulation.
(function () {
  "use strict";
  var native = window.KestrelNative;
  if (!native) return;
  var pending = {}, seq = 0;

  window.__ksResolve = function (id, ok, payload) {
    var p = pending[id]; if (!p) return; delete pending[id];
    try { ok ? p.res(payload != null ? JSON.parse(payload) : undefined) : p.rej(new Error(payload || "failed")); }
    catch (e) { p.rej(e); }
  };

  function call(method, arg) {
    return new Promise(function (res, rej) {
      var id = "r" + (++seq); pending[id] = {res: res, rej: rej};
      try { native[method](id, arg == null ? "" : arg); }
      catch (e) { delete pending[id]; rej(e); }
    });
  }

  window.KestrelBridge = {
    info: function () { return call("info"); },
    // Resolves true/false for the UI; the reason for a "no" is kept in window.__ksRootInfo.
    requestRoot: function () {
      return call("requestRoot").then(function (r) {
        var o = r && typeof r === "object" ? r : {};
        window.__ksRootInfo = o; return !!o.ok;
      });
    },
    openManager: function () { return call("openManager"); },
    checkRoot: function () { return call("checkRoot"); },
    task: function (kind, g, v) { return call("task", JSON.stringify({kind: kind, version: v, game: {id: g.id, name: g.name, "package": g.package}})); },
    stop: function (g) { return call("stop", JSON.stringify({game: {id: g.id}})); },
    // action is "status" (read the key file) or "activate" (lock a pasted key to this headset).
    license: function (action, key) { return call("license", JSON.stringify({action: action || "status", key: key || ""})); }
  };
})();
