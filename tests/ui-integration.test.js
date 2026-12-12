"use strict";

// Offline checks only: no application server, real sites or personal data.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { execFileSync } = require("node:child_process");
const root = path.join(__dirname, "..");
const read = name => fs.readFileSync(path.join(root, name), "utf8");
const original = name => execFileSync("git", ["show", `HEAD:${name}`], { cwd: root, encoding: "utf8" });
const normalize = text => text.replace(/\r\n/g, "\n");
const html = read("ui/index.html");
const script = read("ui/app.js");

function identifiers(text) {
  return [...text.matchAll(/(?:^|\s)(id|data-tab|data-view|data-goto|data-filter|data-tut-filter)\s*=\s*["']([^"']+)["']/g)]
    .map(match => `${match[1]}=${match[2]}`).sort();
}

assert.deepEqual(identifiers(html), identifiers(original("ui/index.html")), "Existing IDs and data attributes must remain unchanged");
assert.equal(normalize(script), normalize(original("ui/app.js")), "Existing JavaScript must remain unchanged");
for (const file of ["app.py", "runner.py", "run_job.py", "matcher.py", "finder.py", "persona.py", "sites.json"]) {
  assert.equal(normalize(read(file)), normalize(original(file)), `${file} must remain unchanged`);
}
assert.ok(html.includes('href="trail-home-overlay.css"') && html.includes('class="maedeh-hero-art"'));
assert.ok(/never enter real personal\s+information/i.test(html), "The demo warning must remain visible in the markup");
const letterView = html.slice(html.indexOf('id="view-letter"'), html.indexOf("<!-- 5. TUTORIALS -->"));
assert.ok(/never enter real personal\s+information/i.test(letterView), "The input screen must warn against real details");
assert.ok(read("ui/trail-home-overlay.css").includes("#findings-list .chain-grid"));
for (const endpoint of ["/api/persona", "/api/sites", "/api/directory", "/api/tutorials", "/api/run", "/api/status", "/report.json", "/replay"]) {
  assert.ok(script.includes(`"${endpoint}"`), `Existing endpoint ${endpoint} must remain in the UI`);
}

const nodes = new Map();
function element(key) {
  if (!nodes.has(key)) nodes.set(key, {
    textContent: "", innerHTML: "", value: "", options: [], style: {}, attributes: {}, handlers: {},
    addEventListener(name, fn) { this.handlers[name] = fn; },
    setAttribute(name, value) { this.attributes[name] = value; },
    getAttribute(name) { return this.attributes[name] || null; }
  });
  return nodes.get(key);
}
const tabs = ["home", "test", "directory", "tutorials"].map(tab => ({
  dataset: { tab }, attributes: {}, handlers: {},
  setAttribute(name, value) { this.attributes[name] = value; },
  addEventListener(name, fn) { this.handlers[name] = fn; }
}));
const gotos = ["test", "directory"].map(goto => ({
  dataset: { goto }, handlers: {}, addEventListener(name, fn) { this.handlers[name] = fn; }
}));
const views = ["home", "test", "directory", "tutorials"].map(view => ({
  dataset: { view }, active: false, classList: { toggle(_name, value) { this.owner.active = value; } }
}));
views.forEach(view => { view.classList.owner = view; });
const fakeReport = {
  sites: [], third_parties: [],
  findings: [{
    chain: {
      site: { value: "news.invalid", status: "observed" },
      domain: { value: "receiver.invalid", status: "observed" },
      company: { value: "Sample company", status: "unverified" },
      ask: { route: "none-found", status: "unverified", value: "No confirmed route" },
      stored: { status: "unverified" }
    },
    sent: { field: "email", as: "sha256", location: "url" },
    evidence: "Simulated request"
  }]
};
const fakePersona = { name: "Sample", email: "demo@example.invalid", username: "demo", phone: "000-000-0000", street: "Example Street", city: "Sample City", province: "ON", postal: "A0A 0A0", dob: "1900-01-01", run_id: "sample" };
const fakeSites = { testpage: { name: "Local demo" }, public_sites: [
  { id: "sample", name: "Sample site", category: "Toronto public", approved: true },
  { id: "hidden", name: "Unapproved site", category: "Toronto public", approved: false }
] };
const fakeDirectory = { brokers: [{ company: "Sample company", type: "Example", domains: ["receiver.invalid"], ask: { route: "none-found" } }], opt_out_services: [] };
const fakeTutorials = { checklist: [{ id: "example", label: "Example setting" }], guides: [{ title: "Sample guide", category: "device", steps: [], source_label: "Example", source_url: "https://example.invalid" }] };
const calls = [];
const context = {
  document: {
    querySelector(selector) { return selector === "#letter-company" ? null : element(selector); },
    querySelectorAll(selector) {
      return selector === ".nav-tab" || selector === "[data-tab]" ? tabs : selector === ".view" ? views : selector === "[data-goto]" ? gotos : [];
    },
    addEventListener() {}
  },
  location: { hash: "" }, history: { replaceState() {} },
  fetch(url) {
    calls.push(url);
    if (url === "/api/run") return Promise.resolve({ ok: true, json: () => Promise.resolve({ id: "sample", total: 1 }) });
    if (url === "/api/status") return Promise.resolve({ ok: true, json: () => Promise.resolve({ state: "done", total: 1, done: 1, completed_sites: [], live_findings: [], live_third_parties: [] }) });
    if (url === "/api/health") return Promise.resolve({ ok: true, json: () => Promise.resolve({ ok: true }) });
    if (url === "/api/persona") return Promise.resolve({ ok: true, json: () => Promise.resolve(fakePersona) });
    if (url === "/api/sites") return Promise.resolve({ ok: true, json: () => Promise.resolve(fakeSites) });
    if (url === "/api/directory") return Promise.resolve({ ok: true, json: () => Promise.resolve(fakeDirectory) });
    if (url === "/api/tutorials") return Promise.resolve({ ok: true, json: () => Promise.resolve(fakeTutorials) });
    return Promise.resolve({ ok: true, json: () => Promise.resolve(fakeReport) });
  },
  console
};
const exposed = script.replace(/\s*init\(\);\s*\}\)\(\);\s*$/, "\n  globalThis.__ui = { state, init, switchTab, bindEvents, renderPersona, renderSitesOptions, renderDirectory, renderTutorials, loadReplay, startRun };\n})();\n");
assert.notEqual(exposed, script, "Test harness must not start the application");
// Suppress only the legal-letter initializer in this in-memory test copy.
const safeTestSource = exposed.replace(/(function init\(\)\s*\{\s*bindEvents\(\);)\s*updateLetter\(\);/, "$1");
assert.notEqual(safeTestSource, exposed, "The legal-letter initializer must not run in this test");
vm.runInNewContext(safeTestSource, context, { filename: "ui/app.js" });
const ui = context.__ui;

ui.bindEvents();
gotos.find(button => button.dataset.goto === "directory").handlers.click();
assert.equal(tabs.find(tab => tab.dataset.tab === "directory").attributes["aria-selected"], "true");
assert.equal(views.find(view => view.dataset.view === "directory").active, true);

ui.state.persona = fakePersona;
ui.renderPersona();
assert.equal(element("#p-name").textContent, "Sample");
assert.equal(element("#p-email").textContent, "demo@example.invalid");

ui.state.sites = fakeSites;
ui.renderSitesOptions();
assert.ok(element("#run-mode").innerHTML.includes("Sample site"));
assert.ok(!element("#run-mode").innerHTML.includes("Unapproved site"));

ui.state.directory = fakeDirectory;
ui.renderDirectory();
assert.ok(element("#directory-list").innerHTML.includes("Sample company"));
element("#dir-search").value = "not found";
element("#dir-search").handlers.input();
assert.ok(element("#directory-list").innerHTML.includes("No matching companies"));
ui.state.search = "";
ui.state.tutorials = fakeTutorials;
ui.renderTutorials();
assert.ok(element("#tut-guides-list").innerHTML.includes("Sample guide"));

(async () => {
  calls.length = 0;
  ui.init();
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(calls, ["/api/health", "/api/directory", "/api/tutorials", "/api/sites", "/api/persona"]);
  assert.equal(element("#server-badge").textContent, "Local server ready");
  assert.equal(element("#p-email").textContent, "demo@example.invalid");
  assert.ok(element("#run-mode").innerHTML.includes("Sample site"));
  calls.length = 0;
  element("#btn-replay").handlers.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(calls, ["/replay"]);
  assert.ok(element("#findings-list").innerHTML.includes("news.invalid"));
  assert.ok(element("#findings-list").innerHTML.includes("receiver.invalid"));
  assert.ok(element("#findings-list").innerHTML.includes("Sample company"));
  assert.equal(element("#findings-count").textContent, "1 finding");
  calls.length = 0;
  element("#run-mode").value = "testpage";
  ui.state.serverOk = true;
  element("#sniffer-toggle").handlers.click();
  assert.equal(element("#btn-launch").disabled, false);
  element("#btn-launch").handlers.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(calls, ["/api/run", "/api/status", "/report.json"]);
  assert.ok(element("#run-status-text").textContent.includes("Live check finished"));
  console.log("UI integration checks passed (mocked endpoints, fictional data; no real live test or legal letter).");
})().catch(error => { console.error(error); process.exitCode = 1; });
