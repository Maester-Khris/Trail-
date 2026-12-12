(function () {
  "use strict";

  var state = {
    tab: "home",
    serverOk: false,
    snifferArmed: false,
    running: false,
    pollTimer: null,
    directory: { brokers: [], opt_out_services: [] },
    tutorials: { guides: [], checklist: [] },
    tutFilter: "all",
    tutChecked: {},
    sites: { testpage: {}, public_sites: [] },
    persona: null,
    filter: "all",
    search: "",
    report: null,
    selectedCompany: "",
    selectedDomain: ""
  };

  function qs(sel, root) {
    return (root || document).querySelector(sel);
  }

  function qsa(sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  }

  function esc(val) {
    return String(val == null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function switchTab(tabId) {
    var valid = ["home", "test", "directory", "letter", "tutorials"];
    if (valid.indexOf(tabId) === -1) tabId = "home";
    state.tab = tabId;

    qsa(".nav-tab").forEach(function (btn) {
      btn.setAttribute("aria-selected", btn.dataset.tab === tabId ? "true" : "false");
    });

    qsa(".view").forEach(function (sec) {
      sec.classList.toggle("is-active", sec.dataset.view === tabId);
    });

    if (location.hash !== "#" + tabId) {
      history.replaceState(null, "", "#" + tabId);
    }
  }

  function formatDates() {
    var now = new Date();
    var due = new Date(now.getTime() + 30 * 24 * 60 * 60 * 1000);
    var fmt = function (d) {
      return d.toISOString().slice(0, 10);
    };
    return { today: fmt(now), due: fmt(due) };
  }

  function updateLetter() {
    var companyEl = qs("#letter-company");
    var domainEl = qs("#letter-domain");
    var senderEl = qs("#letter-sender");
    var emailEl = qs("#letter-email");
    var datesEl = qs("#letter-dates");
    var bodyEl = qs("#letter-body");
    if (!companyEl || !bodyEl) return;

    var dates = formatDates();
    datesEl.textContent = "Sent date: " + dates.today + " \u2022 30-day PIPEDA reply due: " + dates.due;

    var company = companyEl.value || "Privacy Officer";
    var domain = (domainEl.value || "").trim();
    var sender = (senderEl.value || "Sam Rivera").trim();
    var email = (emailEl.value || "sam.rivera@example.com").trim();

    var observedLine = domain
      ? "Our local test observed details sent to your domain (" + domain + ") on " + dates.today + "."
      : "I am writing regarding personal information your organization may hold or process.";

    bodyEl.value =
      "Date: " + dates.today + "\n" +
      "To: Privacy Officer, " + company + "\n" +
      "Subject: PIPEDA Access and Consent Withdrawal Request (Reply due " + dates.due + ")\n\n" +
      "Dear Privacy Officer,\n\n" +
      observedLine + "\n\n" +
      "Under the Personal Information Protection and Electronic Documents Act (PIPEDA), please:\n" +
      "1. Confirm what personal information you hold about me (including hashed email identifiers).\n" +
      "2. Provide the source from which you obtained this information and any third parties it has been shared with.\n" +
      "3. Withdraw my consent for marketing, profiling, or third-party sharing where permitted by law.\n\n" +
      "Please reply to " + email + " within 30 calendar days (by " + dates.due + "), as required under PIPEDA.\n\n" +
      "Sincerely,\n" +
      sender + "\n" +
      email;
  }

  function openLetterFor(companyName, domainName) {
    var select = qs("#letter-company");
    if (select && companyName) {
      var found = Array.prototype.some.call(select.options, function (opt) {
        return opt.value === companyName;
      });
      if (!found) {
        var extra = document.createElement("option");
        extra.value = companyName;
        extra.textContent = companyName;
        select.appendChild(extra);
      }
      select.value = companyName;
    }
    if (qs("#letter-domain")) {
      qs("#letter-domain").value = domainName || "";
    }
    updateLetter();
    switchTab("letter");
  }

  function renderPersona() {
    if (!state.persona) return;
    var p = state.persona;
    if (qs("#p-name")) qs("#p-name").textContent = p.name || "Sam Rivera";
    if (qs("#p-email")) qs("#p-email").textContent = p.email || "";
    if (qs("#p-username")) qs("#p-username").textContent = p.username || ("samrivera_" + (p.run_id || "demo"));
    if (qs("#p-phone")) qs("#p-phone").textContent = p.phone || "416-555-0142";
    var addrParts = [p.street, p.city || "Toronto", p.province || "ON", p.postal || "M5V 0A1"].filter(Boolean);
    if (qs("#p-address")) qs("#p-address").textContent = addrParts.join(", ");
    if (qs("#p-dob")) qs("#p-dob").textContent = (p.dob || "1991-04-17") + " \u2022 ID " + (p.run_id || "demo");
  }

  function updateSelectedTargetNote() {
    var sel = qs("#run-mode");
    var note = qs("#sites-note");
    if (!sel || !note) return;
    var val = sel.value;
    if (val === "testpage") {
      note.textContent = "Safe local page simulates a third-party SHA-256 email leak on blur.";
      return;
    }
    var pub = (state.sites.public_sites || []).filter(function (s) { return s.approved; });
    if (val.indexOf("batch:") === 0) {
      var catMap = {
        "batch:marketplaces": "Marketplaces & retail",
        "batch:streaming": "Streaming & media",
        "batch:toronto": "Toronto public"
      };
      var group = val === "batch:all" ? pub : pub.filter(function (s) { return s.category === catMap[val]; });
      note.textContent = "Runs " + group.length + " sites: " + group.map(function (s) { return s.name; }).join(", ");
      return;
    }
    var found = pub.filter(function (s) { return s.id === val; })[0];
    note.textContent = found ? ("Target URL: " + found.url + " (never submits forms or logs in)") : "";
  }

  function renderSitesOptions() {
    var sel = qs("#run-mode");
    if (!sel) return;
    var prev = sel.value || "testpage";
    var pub = (state.sites.public_sites || []).filter(function (s) { return s.approved; });

    var html = '<optgroup label="Local offline demo">' +
      '<option value="testpage">' + esc((state.sites.testpage && state.sites.testpage.name) || "Local Tracker Test Page (Safe offline demo)") + "</option>" +
      "</optgroup>";

    var categories = ["Marketplaces & retail", "Streaming & media", "Toronto public"];
    categories.forEach(function (cat) {
      var items = pub.filter(function (s) { return s.category === cat; });
      if (items.length === 0) return;
      html += '<optgroup label="' + esc(cat) + '">';
      items.forEach(function (s) {
        html += '<option value="' + esc(s.id) + '">' + esc(s.name) + "</option>";
      });
      html += "</optgroup>";
    });

    if (pub.length > 0) {
      html += '<optgroup label="Multi-site batches">' +
        '<option value="batch:marketplaces">All Marketplaces &amp; Retail</option>' +
        '<option value="batch:streaming">All Streaming &amp; Media</option>' +
        '<option value="batch:toronto">All Toronto Public Sites</option>' +
        '<option value="batch:all">All Approved Sites (' + pub.length + ")</option>" +
        "</optgroup>";
    }

    sel.innerHTML = html;
    if (Array.prototype.some.call(sel.options, function (o) { return o.value === prev; })) {
      sel.value = prev;
    }
    updateSelectedTargetNote();
  }

  function renderDirectory() {
    var listEl = qs("#directory-list");
    var svcEl = qs("#services-list");
    var selectEl = qs("#letter-company");
    if (!listEl) return;

    var query = state.search.trim().toLowerCase();
    var brokers = state.directory.brokers || [];

    if (selectEl && selectEl.options.length === 0) {
      brokers.forEach(function (b) {
        var opt = document.createElement("option");
        opt.value = b.company;
        opt.textContent = b.company;
        selectEl.appendChild(opt);
      });
      updateLetter();
    }

    var filtered = brokers.filter(function (b) {
      var route = (b.ask && b.ask.route) || "none-found";
      if (state.filter === "self-service" && route !== "self-service") return false;
      if (state.filter === "email" && route !== "email") return false;
      if (state.filter === "other" && (route === "self-service" || route === "email")) return false;
      if (!query) return true;
      var hay = [b.company, b.type, b.holds, (b.domains || []).join(" "), (b.ask && b.ask.value) || ""].join(" ").toLowerCase();
      return hay.indexOf(query) !== -1;
    });

    if (filtered.length === 0) {
      listEl.innerHTML = '<li class="flat-row muted">No matching companies in directory.</li>';
    } else {
      listEl.innerHTML = filtered.map(function (b) {
        var ask = b.ask || {};
        var routeLabel = ask.route === "self-service" ? "Self-service" : ask.route === "email" ? "Email / Officer" : ask.route === "form" ? "Web form" : "Unconfirmed";
        var pillClass = ask.route === "self-service" ? "pill pill-ok" : ask.route === "none-found" ? "pill pill-warn" : "pill";
        var domainsHtml = (b.domains || []).map(function (d) {
          return '<span class="domain-chip">' + esc(d) + "</span>";
        }).join("");
        var actionLink = ask.url
          ? '<a class="btn btn-sm" href="' + esc(ask.url) + '" target="_blank" rel="noopener">Open opt-out / privacy link</a>'
          : "";
        var policyLink = b.privacy_page && b.privacy_page !== ask.url
          ? '<a class="btn btn-sm" href="' + esc(b.privacy_page) + '" target="_blank" rel="noopener">Privacy notice</a>'
          : "";
        var firstDomain = (b.domains && b.domains[0]) || "";

        return (
          '<li class="flat-row">' +
            '<div class="row-head">' +
              '<div><h3>' + esc(b.company) + '</h3><span class="muted">' + esc(b.type) + " &middot; " + esc(b.based_in) + "</span></div>" +
              '<span class="' + pillClass + '">' + esc(routeLabel) + "</span>" +
            "</div>" +
            '<div class="domain-chips">' + domainsHtml + "</div>" +
            "<p><strong>Holds:</strong> " + esc(b.holds) + "</p>" +
            '<p class="muted"><strong>How to ask:</strong> ' + esc(ask.value) + " (" + esc(b.status) + ")</p>" +
            '<div class="btn-row">' +
              actionLink +
              policyLink +
              '<button type="button" class="btn btn-sm" data-draft-company="' + esc(b.company) + '" data-draft-domain="' + esc(firstDomain) + '">Draft PIPEDA letter &rarr;</button>' +
            "</div>" +
          "</li>"
        );
      }).join("");
    }

    if (svcEl) {
      svcEl.innerHTML = (state.directory.opt_out_services || []).map(function (s) {
        return (
          '<li class="flat-row">' +
            '<div class="row-head">' +
              '<div><h3>' + esc(s.service) + '</h3><p class="muted">' + esc(s.what) + "</p></div>" +
              '<a class="btn btn-sm" href="' + esc(s.url) + '" target="_blank" rel="noopener">Open (' + esc(s.cost) + ")</a>" +
            "</div>" +
          "</li>"
        );
      }).join("");
    }
  }

  function renderTutorials() {
    var chkWrap = qs("#tut-checklist");
    var chkCount = qs("#tut-checklist-count");
    var guidesWrap = qs("#tut-guides-list");
    var guideCount = qs("#tut-guide-count");
    if (!chkWrap || !guidesWrap) return;

    var checklist = state.tutorials.checklist || [];
    var doneCount = checklist.filter(function (c) { return !!state.tutChecked[c.id]; }).length;
    if (chkCount) chkCount.textContent = doneCount + " / " + checklist.length + " done";

    chkWrap.innerHTML = checklist.map(function (item) {
      var checked = !!state.tutChecked[item.id];
      return (
        '<button type="button" class="check-pill" role="checkbox" aria-checked="' + (checked ? "true" : "false") + '" data-tut-check="' + esc(item.id) + '">' +
          '<span class="check-box" aria-hidden="true">' + (checked ? "\u2713" : "") + "</span>" +
          "<span>" + esc(item.label) + "</span>" +
        "</button>"
      );
    }).join("");

    var guides = (state.tutorials.guides || []).filter(function (g) {
      return state.tutFilter === "all" || g.category === state.tutFilter;
    });
    if (guideCount) guideCount.textContent = guides.length + (guides.length === 1 ? " guide" : " guides");

    if (guides.length === 0) {
      guidesWrap.innerHTML = '<li class="flat-row muted">No guides in this category yet.</li>';
      return;
    }

    guidesWrap.innerHTML = guides.map(function (g, idx) {
      var stepsHtml = (g.steps || []).map(function (st) {
        return "<li>" + esc(st) + "</li>";
      }).join("");
      var extraAction = g.category === "cleanup"
        ? '<button type="button" class="btn btn-sm" data-goto="letter">Draft PIPEDA letter &rarr;</button><button type="button" class="btn btn-sm" data-goto="directory">Open broker directory</button>'
        : "";

      return (
        '<li class="flat-row">' +
          '<div class="row-head">' +
            '<h3>' + esc((idx + 1) + ". " + g.title) + "</h3>" +
            '<span class="pill">' + esc(g.badge || g.category) + "</span>" +
          "</div>" +
          "<p><strong>Why it happens:</strong> " + esc(g.why) + "</p>" +
          '<ol class="guide-steps">' + stepsHtml + "</ol>" +
          '<div class="guide-limit"><strong>What it still cannot stop:</strong> ' + esc(g.limit) + "</div>" +
          '<div class="btn-row">' +
            '<a class="btn btn-sm" href="' + esc(g.source_url) + '" target="_blank" rel="noopener">Source: ' + esc(g.source_label) + "</a>" +
            extraAction +
          "</div>" +
        "</li>"
      );
    }).join("");
  }

  function renderFindings(findings) {
    var listEl = qs("#findings-list");
    var countEl = qs("#findings-count");
    if (!listEl) return;

    var items = findings || [];
    countEl.textContent = items.length + (items.length === 1 ? " finding" : " findings");

    if (items.length === 0) {
      listEl.innerHTML = '<li class="flat-row muted">No canary leaks matched in the recorded requests. Check third-party domains below.</li>';
      return;
    }

    listEl.innerHTML = items.map(function (item) {
      var ch = item.chain || {};
      var site = ch.site || {};
      var dom = ch.domain || {};
      var comp = ch.company || {};
      var ask = ch.ask || {};
      var stored = ch.stored || {};
      var sent = item.sent || {};
      var brokerBadge = comp.listed_broker ? '<span class="pill pill-alert">Listed data broker</span>' : '<span class="pill">Third party</span>';
      var askAction = ask.url
        ? '<a class="btn btn-sm" href="' + esc(ask.url) + '" target="_blank" rel="noopener">Open ask link</a>'
        : "";

      return (
        '<li class="flat-row">' +
          '<div class="row-head">' +
            '<div><strong>' + esc(sent.field || "detail") + "</strong> sent as <code>" + esc(sent.as || "unknown") + "</code> in <code>" + esc(sent.location || "request") + "</code></div>" +
            brokerBadge +
          "</div>" +
          '<div class="chain-grid">' +
            '<div class="chain-cell"><span class="chain-label">01 Site</span><strong>' + esc(site.value) + '</strong><span class="pill pill-ok">' + esc(site.status) + "</span></div>" +
            '<div class="chain-cell"><span class="chain-label">02 Domain</span><strong>' + esc(dom.value) + '</strong><span class="pill pill-ok">' + esc(dom.status) + "</span></div>" +
            '<div class="chain-cell"><span class="chain-label">03 Company</span><strong>' + esc(comp.value) + '</strong><span class="pill">' + esc(comp.status) + "</span></div>" +
            '<div class="chain-cell"><span class="chain-label">04 Where to ask</span><strong>' + esc(ask.route || "none-found") + '</strong><span class="pill">' + esc(ask.status || "sourced") + "</span></div>" +
            '<div class="chain-cell"><span class="chain-label">05 Stored / sold</span><strong>Unknown</strong><span class="pill pill-warn">' + esc(stored.status || "unverified") + "</span></div>" +
          "</div>" +
          '<p class="muted">' + esc(ask.value) + "</p>" +
          '<div class="evidence-line">' + esc(item.evidence) + "</div>" +
          '<div class="btn-row" style="margin-top: 12px;">' +
            askAction +
            '<button type="button" class="btn btn-sm" data-draft-company="' + esc(comp.value) + '" data-draft-domain="' + esc(dom.value) + '">Draft PIPEDA letter &rarr;</button>' +
          "</div>" +
        "</li>"
      );
    }).join("");
  }

  function renderThirdParties(tps) {
    var wrap = qs("#tp-table-wrap");
    var countEl = qs("#tp-count");
    if (!wrap) return;
    var rows = tps || [];
    countEl.textContent = rows.length + (rows.length === 1 ? " domain" : " domains");
    if (rows.length === 0) {
      wrap.innerHTML = '<p class="muted">No third-party requests recorded yet.</p>';
      return;
    }
    wrap.innerHTML =
      '<table class="data-table">' +
        "<thead><tr><th>Site visited</th><th>Third-party domain</th><th>Company</th><th>Requests</th></tr></thead>" +
        "<tbody>" +
        rows.map(function (r) {
          return (
            "<tr>" +
              "<td>" + esc(r.site) + "</td>" +
              "<td><code>" + esc(r.domain) + "</code></td>" +
              "<td>" + esc(r.company || "Third party, not a listed broker") + "</td>" +
              '<td class="tabular">' + esc(r.requests) + "</td>" +
            "</tr>"
          );
        }).join("") +
        "</tbody>" +
      "</table>";
  }

  function renderSiteProgress(sites) {
    var listEl = qs("#site-progress-list");
    if (!listEl) return;
    var items = sites || [];
    if (items.length === 0) {
      listEl.innerHTML = '<li class="flat-row muted">Waiting for first site to finish...</li>';
      return;
    }
    listEl.innerHTML = items.map(function (s) {
      var pillClass = s.status === "ok" ? "pill pill-ok" : "pill pill-warn";
      var emailText = s.email_filled ? "email filled (no submit)" : "no newsletter box filled";
      return (
        '<li class="flat-row">' +
          '<div class="row-head">' +
            '<div><strong>' + esc(s.name || s.site) + '</strong> <span class="muted">(' + esc(s.site) + ")</span></div>" +
            '<span class="' + pillClass + '">' + esc(s.status) + (s.http_status ? " &middot; HTTP " + esc(s.http_status) : "") + "</span>" +
          "</div>" +
          '<p class="muted tabular">' + esc(emailText) + " &middot; " + esc(s.third_party_domain_count) + " third-party domains &middot; " + esc(s.canary_hit_count) + " canary hits" + (s.note ? " &middot; " + esc(s.note) : "") + "</p>" +
        "</li>"
      );
    }).join("");
  }

  function updateLaunchButton() {
    var launchBtn = qs("#btn-launch");
    var hint = qs("#launch-hint");
    if (!launchBtn) return;
    var canRun = state.serverOk && state.snifferArmed && !state.running;
    launchBtn.disabled = !canRun;
    if (!state.serverOk) {
      hint.textContent = "Server offline — use Replay recorded run or start python checker/app.py.";
    } else if (!state.snifferArmed) {
      hint.textContent = "Arm the request sniffer above to enable launching a check.";
    } else if (state.running) {
      hint.textContent = "Automated Chrome check is running — watching live requests...";
    } else {
      hint.textContent = "Sniffer armed. Ready to launch automated Chrome check.";
    }
  }

  function applyReport(rep, labelPrefix) {
    state.report = rep;
    if (rep.persona) {
      state.persona = rep.persona;
      renderPersona();
    }
    var sites = rep.sites || [];
    var tps = rep.third_parties || [];
    var fcount = (rep.findings || []).length;
    qs("#run-counter").textContent = sites.length + " / " + sites.length + " sites";
    qs("#progress-fill").style.transform = "scaleX(1)";
    qs("#run-status-text").textContent =
      (labelPrefix || "Loaded report") +
      " \u2014 " + fcount + " canary leak" + (fcount === 1 ? "" : "s") +
      ", " + tps.length + " third-party domain" + (tps.length === 1 ? "" : "s") +
      (rep.run && rep.run.date ? " (" + rep.run.date + ")" : "");
    renderSiteProgress(sites);
    renderFindings(rep.findings || []);
    renderThirdParties(rep.third_parties || []);
  }

  function pollStatus() {
    fetch("/api/status")
      .then(function (r) { return r.json(); })
      .then(function (st) {
        var total = st.total || 1;
        var done = st.done || 0;
        var ratio = Math.max(0, Math.min(1, done / total));
        qs("#run-counter").textContent = done + " / " + st.total + " sites";
        qs("#progress-fill").style.transform = "scaleX(" + ratio + ")";

        if (st.persona) {
          state.persona = st.persona;
          renderPersona();
        }
        renderSiteProgress(st.completed_sites || []);
        renderFindings(st.live_findings || []);
        renderThirdParties(st.live_third_parties || []);

        if (st.state === "running") {
          qs("#run-status-text").textContent = "Browsing: " + (st.site || "starting Chrome...");
          state.pollTimer = setTimeout(pollStatus, 700);
          return;
        }

        state.running = false;
        updateLaunchButton();
        if (st.state === "done") {
          fetch("/report.json")
            .then(function (r) { return r.json(); })
            .then(function (rep) { applyReport(rep, "Live check finished"); });
        } else if (st.state === "error") {
          qs("#run-status-text").textContent = "Run error: " + (st.error || "unknown error");
        }
      })
      .catch(function () {
        state.running = false;
        updateLaunchButton();
      });
  }

  function startRun() {
    var target = qs("#run-mode").value;
    var headedBtn = qs("#run-headed");
    var headed = !!(headedBtn && headedBtn.getAttribute("aria-checked") === "true");
    state.running = true;
    updateLaunchButton();
    qs("#run-status-text").textContent = "Launching Chrome and arming request capture...";
    qs("#progress-fill").style.transform = "scaleX(0.08)";
    qs("#site-progress-list").innerHTML = '<li class="flat-row muted">Starting browser...</li>';
    qs("#findings-list").innerHTML = '<li class="flat-row muted">Watching requests for canary hits...</li>';

    fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target: target, sniffer_armed: state.snifferArmed, headed: headed })
    })
      .then(function (r) {
        return r.json().then(function (body) { return { ok: r.ok, body: body }; });
      })
      .then(function (res) {
        if (!res.ok) {
          state.running = false;
          updateLaunchButton();
          qs("#run-status-text").textContent = res.body.error || "Could not start run.";
          return;
        }
        pollStatus();
      })
      .catch(function () {
        state.running = false;
        updateLaunchButton();
        qs("#run-status-text").textContent = "Network error reaching local server.";
      });
  }

  function loadReplay() {
    fetch("/replay")
      .then(function (r) {
        if (!r.ok) throw new Error("missing");
        return r.json();
      })
      .then(function (rep) {
        applyReport(rep, "Replayed recorded run (offline safe)");
      })
      .catch(function () {
        qs("#run-status-text").textContent = "No recorded replay file available yet.";
      });
  }

  function bindEvents() {
    qsa("[data-tab]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchTab(btn.dataset.tab);
      });
    });

    qsa("[data-goto]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchTab(btn.dataset.goto);
      });
    });

    var snifferBtn = qs("#sniffer-toggle");
    if (snifferBtn) {
      snifferBtn.addEventListener("click", function () {
        state.snifferArmed = !state.snifferArmed;
        snifferBtn.setAttribute("aria-checked", state.snifferArmed ? "true" : "false");
        qs("#sniffer-label").textContent = state.snifferArmed
          ? "Sniffer armed \u2014 watching"
          : "Turn on request sniffer";
        updateLaunchButton();
      });
    }

    var runModeEl = qs("#run-mode");
    if (runModeEl) runModeEl.addEventListener("change", updateSelectedTargetNote);

    var headedBtn = qs("#run-headed");
    if (headedBtn) {
      headedBtn.addEventListener("click", function () {
        var on = headedBtn.getAttribute("aria-checked") === "true";
        headedBtn.setAttribute("aria-checked", on ? "false" : "true");
        headedBtn.textContent = on ? "Chrome window: headless" : "Chrome window: visible";
      });
    }

    var launchBtn = qs("#btn-launch");
    if (launchBtn) launchBtn.addEventListener("click", startRun);

    var replayBtn = qs("#btn-replay");
    if (replayBtn) replayBtn.addEventListener("click", loadReplay);

    var newPersonaBtn = qs("#btn-new-persona");
    if (newPersonaBtn) {
      newPersonaBtn.addEventListener("click", function () {
        fetch("/api/persona")
          .then(function (r) { return r.json(); })
          .then(function (p) {
            state.persona = p;
            renderPersona();
          });
      });
    }

    var searchEl = qs("#dir-search");
    if (searchEl) {
      searchEl.addEventListener("input", function () {
        state.search = searchEl.value;
        renderDirectory();
      });
    }

    qsa("[data-filter]").forEach(function (chip) {
      chip.addEventListener("click", function () {
        state.filter = chip.dataset.filter;
        qsa("[data-filter]").forEach(function (c) {
          c.setAttribute("aria-pressed", c.dataset.filter === state.filter ? "true" : "false");
        });
        renderDirectory();
      });
    });

    qsa("[data-tut-filter]").forEach(function (chip) {
      chip.addEventListener("click", function () {
        state.tutFilter = chip.dataset.tutFilter;
        qsa("[data-tut-filter]").forEach(function (c) {
          c.setAttribute("aria-pressed", c.dataset.tutFilter === state.tutFilter ? "true" : "false");
        });
        renderTutorials();
      });
    });

    document.addEventListener("click", function (ev) {
      var chk = ev.target.closest("[data-tut-check]");
      if (chk) {
        var cid = chk.dataset.tutCheck;
        state.tutChecked[cid] = !state.tutChecked[cid];
        try { localStorage.setItem("trail_tut_checked", JSON.stringify(state.tutChecked)); } catch (_e) {}
        renderTutorials();
        return;
      }
      var gotoBtn = ev.target.closest("[data-goto]");
      if (gotoBtn) {
        switchTab(gotoBtn.dataset.goto);
        return;
      }
      var btn = ev.target.closest("[data-draft-company]");
      if (!btn) return;
      openLetterFor(btn.dataset.draftCompany, btn.dataset.draftDomain || "");
    });

    ["#letter-company", "#letter-domain", "#letter-sender", "#letter-email"].forEach(function (sel) {
      var el = qs(sel);
      if (el) el.addEventListener("input", updateLetter);
      if (el) el.addEventListener("change", updateLetter);
    });

    var copyBtn = qs("#btn-copy-letter");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        var text = qs("#letter-body").value;
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(function () {
            qs("#copy-status").textContent = "Copied to clipboard.";
          });
        } else {
          qs("#letter-body").select();
          document.execCommand("copy");
          qs("#copy-status").textContent = "Selected letter text.";
        }
      });
    }
  }

  function init() {
    bindEvents();
    updateLetter();

    var hashTab = (location.hash || "").replace("#", "");
    if (hashTab) switchTab(hashTab);

    fetch("/api/health")
      .then(function (r) { return r.json(); })
      .then(function (h) {
        state.serverOk = !!(h && h.ok);
        qs("#server-badge").textContent = state.serverOk ? "Local server ready" : "Offline sample mode";
        updateLaunchButton();
      })
      .catch(function () {
        state.serverOk = false;
        qs("#server-badge").textContent = "Offline mode";
        qs("#offline-banner").hidden = false;
        updateLaunchButton();
      });

    fetch("/api/directory")
      .then(function (r) { return r.json(); })
      .then(function (d) {
        state.directory = d;
        renderDirectory();
      })
      .catch(function () {});

    try {
      var saved = JSON.parse(localStorage.getItem("trail_tut_checked") || "{}");
      if (saved && typeof saved === "object") state.tutChecked = saved;
    } catch (_e) {}

    fetch("/api/tutorials")
      .then(function (r) { return r.json(); })
      .then(function (t) {
        state.tutorials = t;
        renderTutorials();
      })
      .catch(function () {});

    fetch("/api/sites")
      .then(function (r) { return r.json(); })
      .then(function (s) {
        state.sites = s;
        renderSitesOptions();
      })
      .catch(function () {});

    fetch("/api/persona")
      .then(function (r) { return r.json(); })
      .then(function (p) {
        state.persona = p;
        renderPersona();
      })
      .catch(function () {});
  }

  init();
})();
