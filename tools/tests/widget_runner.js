/* Load one widget file outside the browser and evaluate calls on its `model`.

   node tools/tests/widget_runner.js src/widgets/NAME.js NAME calls.json
   calls.json = [[method, [args…]], …]  →  prints a JSON array with one result per call. */
var fs = require('fs');
global.window = { SVLAB_WIDGETS: {} };
(0, eval)(fs.readFileSync(process.argv[2], 'utf8'));
var model = global.window.SVLAB_WIDGETS[process.argv[3]].model;
var calls = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
process.stdout.write(JSON.stringify(calls.map(function (c) { return model[c[0]].apply(null, c[1]); })));
