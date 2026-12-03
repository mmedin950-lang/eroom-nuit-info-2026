// EROOM live meter: measures what this browser actually downloaded for this page
// (Resource Timing API) and compares with the previous page of the visit.
addEventListener('load', function () {
  setTimeout(function () {
    var out = document.getElementById('live');
    if (!out || !performance.getEntriesByType) return;
    var all = performance.getEntriesByType('navigation').concat(performance.getEntriesByType('resource'));
    var net = 0, body = 0;
    all.forEach(function (e) {
      if (e.name.indexOf(location.origin) !== 0 && e.name.indexOf('data:') !== 0) return;
      net += e.transferSize || 0;
      body += e.decodedBodySize || 0;
    });
    var kb = function (b) { return (b / 1024).toFixed(1).replace('.', ',') + ' ko'; };
    var msg = 'Mesuré par votre navigateur : ' + kb(body) + ' décodés, ' + kb(net) + ' transférés';
    try {
      var prev = +sessionStorage.getItem('eroom');
      if (prev > 0) msg += ' · page précédente : ' + kb(prev) + ' (' + Math.round((body / prev - 1) * 100) + ' %)';
      sessionStorage.setItem('eroom', body);
    } catch (e) {}
    out.textContent = msg + '.';
  }, 0);
});
