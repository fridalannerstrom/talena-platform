(function () {
  "use strict";

  function isSwedish() {
    return (document.documentElement.lang || "")
      .toLowerCase()
      .startsWith("sv");
  }

  function escapeHtml(value) {
    return String(value || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function initCandidateSearch() {
    const searchInput = document.getElementById("candidateSearch");
    const table = document.getElementById("candidateTable");

    if (!searchInput || !table) {
      return;
    }

    searchInput.addEventListener("input", function () {
      const query = searchInput.value.trim().toLowerCase();
      const rows = table.querySelectorAll("tbody tr");

      rows.forEach(function (row) {
        row.style.display = row.innerText.toLowerCase().includes(query)
          ? ""
          : "none";
      });
    });
  }

  function parseScoreOutOfFive(value) {
    const normalized = String(value || "")
      .trim()
      .replace(",", ".");
    const match = normalized.match(/([0-9]+(?:\.[0-9]+)?)\s*\/\s*5/);

    if (!match) {
      return null;
    }

    const parsed = Number.parseFloat(match[1]);

    if (!Number.isFinite(parsed)) {
      return null;
    }

    return Math.max(0, Math.min(5, parsed));
  }

  function parseBareScore(value) {
    const normalized = String(value || "")
      .trim()
      .replace(",", ".");
    const match = normalized.match(/([0-9]+(?:\.[0-9]+)?)/);

    if (!match) {
      return null;
    }

    const parsed = Number.parseFloat(match[1]);
    if (!Number.isFinite(parsed)) {
      return null;
    }

    return Math.max(0, Math.min(5, parsed));
  }

  function initTeamStyleRankBars() {
    const rows = document.querySelectorAll(
      ".talena-team-page .team-style-rank-row"
    );

    rows.forEach(function (row) {
      const fill = row.querySelector(".team-style-bar-fill");
      const score = row.querySelector(".team-style-rank-score");

      if (!fill || !score) {
        return;
      }

      const value = parseScoreOutOfFive(score.textContent || "");

      if (value === null) {
        fill.style.width = "0%";
        fill.classList.add("is-empty");
        return;
      }

      const percent = (value / 5) * 100;

      fill.style.width = `${percent}%`;
      fill.classList.remove("is-empty");
      fill.setAttribute("aria-hidden", "true");
    });
  }

  function initTeamModelGuide() {
    const chartElement = document.getElementById("teamStylePreferenceWheel");
    const analyticsCard = chartElement && chartElement.closest(".card");

    if (!analyticsCard || document.querySelector(".team-model-guide-card")) {
      return;
    }

    const sv = isSwedish();
    const copy = sv
      ? {
          eyebrow: "OM MODELLEN",
          title: "Så tolkar du teamrapporten",
          intro: "Teamstilarna beskriver hur olika preferenser kan bidra till hur ett team utforskar, leder, levererar och kritiskt granskar. Använd rapporten som stöd för reflektion och samtal, inte som fasta etiketter eller mått på förmåga.",
          open: "Läs om modellen",
          quadrants: [
            ["Utforska", "Nätverkande, nya perspektiv och idéer. Här syns preferenser för att skapa kontakter och utmana etablerade sätt att tänka."],
            ["Leda", "Samordning, riktning och energi. Här syns preferenser för att fatta beslut, påverka och driva teamets arbete framåt."],
            ["Leverera", "Planering, genomförande och samarbete. Här syns preferenser för att skapa struktur och hjälpa teamet att få saker gjorda tillsammans."],
            ["Kritiskt granska", "Analys, kvalitet och uppföljning. Här syns preferenser för att pröva idéer, upptäcka risker och säkerställa att åtaganden håller."]
          ]
        }
      : {
          eyebrow: "ABOUT THE MODEL",
          title: "How to interpret the team report",
          intro: "Team styles describe how different preferences may contribute to the way a team explores, directs, delivers and critically reviews its work. Use the report as a basis for reflection and discussion, not as fixed labels or measures of ability.",
          open: "Read about the model",
          quadrants: [
            ["Exploring", "Networking, new perspectives and ideas. This area reflects preferences for building connections and challenging established ways of thinking."],
            ["Directing", "Coordination, direction and energy. This area reflects preferences for making decisions, influencing and driving the team's work forward."],
            ["Delivering", "Planning, implementation and collaboration. This area reflects preferences for creating structure and helping the team turn plans into action."],
            ["Critiquing", "Analysis, quality and follow-through. This area reflects preferences for testing ideas, spotting risks and making sure commitments hold up."]
          ]
        };

    const quadrantHtml = copy.quadrants.map(function (item) {
      return `
        <div class="team-model-quadrant">
          <div class="team-model-quadrant-title">${escapeHtml(item[0])}</div>
          <p>${escapeHtml(item[1])}</p>
        </div>
      `;
    }).join("");

    const wrapper = document.createElement("div");
    wrapper.className = "card mb-4 team-model-guide-card";
    wrapper.innerHTML = `
      <details class="team-model-guide">
        <summary>
          <div>
            <div class="team-guide-eyebrow"><span></span>${escapeHtml(copy.eyebrow)}</div>
            <div class="team-guide-title">${escapeHtml(copy.title)}</div>
            <p class="team-guide-intro">${escapeHtml(copy.intro)}</p>
          </div>
          <div class="team-guide-toggle">
            <span>${escapeHtml(copy.open)}</span>
            <span class="team-guide-chevron" aria-hidden="true">⌄</span>
          </div>
        </summary>
        <div class="team-model-guide-body">
          <div class="team-model-quadrant-grid">${quadrantHtml}</div>
        </div>
      </details>
    `;

    analyticsCard.parentNode.insertBefore(wrapper, analyticsCard);
  }

  function createMemberRadar(canvas, labels, values) {
    if (!canvas || canvas.dataset.chartReady === "true") {
      return;
    }

    if (typeof window.Chart === "undefined") {
      return;
    }

    canvas.dataset.chartReady = "true";

    new window.Chart(canvas, {
      type: "radar",
      data: {
        labels: labels,
        datasets: [
          {
            data: values,
            borderColor: "#FF6F61",
            backgroundColor: "rgba(255, 111, 97, 0.12)",
            pointBackgroundColor: "#FF6F61",
            pointBorderColor: "#ffffff",
            pointBorderWidth: 2,
            pointRadius: 2.5,
            pointHoverRadius: 3.5,
            borderWidth: 2,
            fill: true
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          r: {
            min: 0,
            max: 5,
            angleLines: { color: "rgba(117, 105, 99, 0.10)" },
            grid: { color: "rgba(117, 105, 99, 0.10)" },
            pointLabels: {
              color: "#6F6762",
              padding: 7,
              font: { size: 9, weight: 600 }
            },
            ticks: { display: false, stepSize: 1 }
          }
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            displayColors: false,
            callbacks: {
              label: function (context) {
                return `${context.formattedValue} / 5`;
              }
            }
          }
        }
      }
    });
  }

  function initTeamMemberProfiles() {
    const profiles = Array.from(document.querySelectorAll("[data-team-member-profile]"));
    if (!profiles.length) return;

    const swedish = isSwedish();
    const openLabel = swedish ? "Visa profil" : "View profile";
    const closeLabel = swedish ? "Dölj profil" : "Hide profile";
    const palette = {
      explore: "rgba(239, 94, 82, 0.76)",
      lead: "rgba(207, 137, 127, 0.76)",
      deliver: "rgba(126, 162, 143, 0.76)",
      review: "rgba(197, 151, 79, 0.76)"
    };

    // Use the same server-rendered Sova team-style profile as the candidate sheet.
    // Only the chart is initialised in JavaScript, never the descriptions or scores.
    function renderChart(profile) {
      const canvas = profile.querySelector("[data-team-style-chart]");
      if (!canvas || typeof window.Chart !== "function") return null;
      if (profile._talenaTeamChart) {
        profile._talenaTeamChart.resize();
        return profile._talenaTeamChart;
      }

      const rows = Array.from(profile.querySelectorAll("[data-team-style-chart-item]"));
      if (!rows.length) return null;

      const labels = rows.map(row => row.dataset.styleName);
      const values = rows.map(row => Number(row.dataset.styleScore) || 0);
      const backgrounds = rows.map(row => palette[row.dataset.quadrantKey] || palette.explore);

      profile._talenaTeamChart = new window.Chart(canvas, {
        type: "polarArea",
        data: {
          labels: labels,
          datasets: [{
            data: values,
            backgroundColor: backgrounds,
            borderColor: "#fff",
            borderWidth: 2
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: false,
          layout: { padding: 20 },
          scales: {
            r: {
              min: 0, max: 5, beginAtZero: true,
              ticks: { display: false, stepSize: 1 },
              grid: { color: "rgba(117, 105, 99, 0.12)" },
              angleLines: { color: "rgba(117, 105, 99, 0.12)" },
              pointLabels: {
                display: true,
                centerPointLabels: true,
                color: "#615a56",
                font: { size: 11, weight: "600" }
              }
            }
          },
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                label: context => context.label + ": " + context.formattedValue + " / 5"
              }
            }
          }
        }
      });
      return profile._talenaTeamChart;
    }

    window.TalenaTeamProfileCharts = { render: renderChart };

    profiles.forEach(function (profile) {
      profile.addEventListener("toggle", function () {
        const label = profile.querySelector(".team-member-profile-action-label");
        if (label) label.textContent = profile.open ? closeLabel : openLabel;
        if (profile.open && profile.dataset.hasReport === "true") {
          window.requestAnimationFrame(function () { renderChart(profile); });
        }
      });
    });
  }

  function getTeamStyleGuideCopy() {
    if (isSwedish()) {
      return {
        eyebrow: "TEAMSTILAR",
        title: "Förstå teamstilarna",
        intro: "Varje teamstil kan bidra med något värdefullt och samtidigt innebära möjliga begränsningar när preferensen blir stark eller situationen kräver något annat.",
        contribution: "Kan bidra med",
        watch: "Var uppmärksam på",
        styles: [
          {
            key: "Connector",
            quadrant: "Utforska",
            contribution: "Ett brett nätverk, nya kontakter och förmåga att koppla samman människor och information.",
            watch: "Att mycket tid läggs på interaktion eller att fler personer involveras än situationen kräver."
          },
          {
            key: "Catalyst",
            quadrant: "Utforska",
            contribution: "Nya idéer, alternativa perspektiv och vilja att utmana status quo för att hitta nya vägar framåt.",
            watch: "Förändring för förändringens skull eller lösningar som blir mer komplexa än de behöver vara."
          },
          {
            key: "Director",
            quadrant: "Leda",
            contribution: "Tydlighet kring riktning, roller och beslut samt trygghet i att koordinera och påverka teamet.",
            watch: "Att bli alltför styrande eller gå för snabbt till beslut utan att fånga upp andras perspektiv."
          },
          {
            key: "Energiser",
            quadrant: "Leda",
            contribution: "Energi, tempo och optimism som kan hjälpa teamet genom utmaningar och få saker att hända.",
            watch: "För många samtidiga initiativ, snabba riktningsbyten eller ett tempo som inte fungerar för alla."
          },
          {
            key: "Architect",
            quadrant: "Leverera",
            contribution: "Struktur, planering och förmåga att omsätta idéer till konkreta aktiviteter, resurser och genomförbara planer.",
            watch: "Överplanering som försenar genomförandet eller svårighet att ändra planen när förutsättningarna förändras."
          },
          {
            key: "Harmoniser",
            quadrant: "Leverera",
            contribution: "Stöd, omtanke och uppmärksamhet på andras behov som kan stärka sammanhållning och samarbete.",
            watch: "Att bli alltför angelägen om att tillgodose andra, få svårt att sätta gränser eller bli för beroende av gemensamma arbetssätt."
          },
          {
            key: "Analyst",
            quadrant: "Kritiskt granska",
            contribution: "Objektivitet och analytiskt tänkande som hjälper teamet att pröva alternativ och fatta genomtänkta beslut.",
            watch: "Att analysen tar så mycket plats att handling fördröjs eller att nya idéer möts med mer kritik än situationen behöver."
          },
          {
            key: "Auditor",
            quadrant: "Kritiskt granska",
            contribution: "Kvalitetsmedvetenhet, detaljfokus och uthållighet i att säkerställa att löften och åtaganden faktiskt håller.",
            watch: "Att för mycket tid läggs på detaljer med lågt värde eller att regler och planer följs för strikt när omständigheterna har ändrats."
          }
        ]
      };
    }

    return {
      eyebrow: "TEAM STYLES",
      title: "Understand the team styles",
      intro: "Each team style can make a valuable contribution while also creating possible limitations when the preference becomes strong or the situation calls for something different.",
      contribution: "Can contribute",
      watch: "Watch for",
      styles: [
        {
          key: "Connector",
          quadrant: "Exploring",
          contribution: "A broad network, new connections and the ability to link people with useful information and support.",
          watch: "Spending too much time interacting or involving more people than the situation requires."
        },
        {
          key: "Catalyst",
          quadrant: "Exploring",
          contribution: "New ideas, alternative perspectives and a willingness to challenge the status quo to find new ways forward.",
          watch: "Change for its own sake or solutions that become more complex than they need to be."
        },
        {
          key: "Director",
          quadrant: "Directing",
          contribution: "Clarity about direction, roles and decisions, with confidence in coordinating and influencing the team.",
          watch: "Becoming overly directive or moving to decisions too quickly without hearing other perspectives."
        },
        {
          key: "Energiser",
          quadrant: "Directing",
          contribution: "Energy, pace and optimism that can help the team through challenges and keep action moving.",
          watch: "Too many simultaneous initiatives, rapid changes of direction or a pace that does not work for everyone."
        },
        {
          key: "Architect",
          quadrant: "Delivering",
          contribution: "Structure, planning and the ability to turn ideas into concrete activities, resources and workable plans.",
          watch: "Over-planning that delays action or difficulty adapting the plan when circumstances change."
        },
        {
          key: "Harmoniser",
          quadrant: "Delivering",
          contribution: "Support, consideration and attention to other people's needs, strengthening cohesion and collaboration.",
          watch: "Trying too hard to please others, struggling to set boundaries or relying too heavily on team-based ways of working."
        },
        {
          key: "Analyst",
          quadrant: "Critiquing",
          contribution: "Objectivity and analytical thinking that help the team test alternatives and make well-considered decisions.",
          watch: "Analysis taking so much space that action is delayed or new ideas receive more criticism than the situation needs."
        },
        {
          key: "Auditor",
          quadrant: "Critiquing",
          contribution: "Quality awareness, attention to detail and persistence in making sure promises and commitments hold up.",
          watch: "Spending too much time on low-value details or following rules and plans too rigidly when circumstances have changed."
        }
      ]
    };
  }

  function initTeamStyleGuide() {
    const chartElement = document.getElementById("teamStylePreferenceWheel");
    const page = chartElement && chartElement.closest(".talena-team-page");

    if (!chartElement || !page || document.querySelector(".team-style-guide-card")) {
      return;
    }

    const addCandidatesAction = page.querySelector(
      "a.team-primary-action[href*='/members/']"
    );
    const candidatesCard = addCandidatesAction && addCandidatesAction.closest(".card");

    if (!candidatesCard) {
      return;
    }

    const labels = getTeamStyleLabelMap(chartElement);
    const copy = getTeamStyleGuideCopy();

    const cards = copy.styles.map(function (style) {
      const label = labels[style.key] || style.key;
      return `
        <details class="team-style-guide-item">
          <summary>
            <div>
              <div class="team-style-guide-quadrant">${escapeHtml(style.quadrant)}</div>
              <div class="team-style-guide-name">${escapeHtml(label)}</div>
            </div>
            <span class="team-guide-chevron" aria-hidden="true">⌄</span>
          </summary>
          <div class="team-style-guide-body">
            <div class="team-style-guide-copy team-style-guide-copy-positive">
              <div class="team-style-guide-copy-label">${escapeHtml(copy.contribution)}</div>
              <p>${escapeHtml(style.contribution)}</p>
            </div>
            <div class="team-style-guide-copy team-style-guide-copy-watch">
              <div class="team-style-guide-copy-label">${escapeHtml(copy.watch)}</div>
              <p>${escapeHtml(style.watch)}</p>
            </div>
          </div>
        </details>
      `;
    }).join("");

    const wrapper = document.createElement("div");
    wrapper.className = "card mb-4 team-style-guide-card";
    wrapper.innerHTML = `
      <div class="card-header team-style-guide-header">
        <div>
          <div class="team-guide-eyebrow"><span></span>${escapeHtml(copy.eyebrow)}</div>
          <h2 class="team-section-title">${escapeHtml(copy.title)}</h2>
          <p class="team-section-copy">${escapeHtml(copy.intro)}</p>
        </div>
      </div>
      <div class="card-body">
        <div class="team-style-guide-grid">${cards}</div>
      </div>
    `;

    candidatesCard.parentNode.insertBefore(wrapper, candidatesCard);
  }

  document.addEventListener("DOMContentLoaded", function () {
    initCandidateSearch();
    initTeamStyleRankBars();
    initTeamModelGuide();
    initTeamMemberProfiles();
    initTeamStyleGuide();
  });
})();

(function () {
  "use strict";

  function isSwedish() {
    return (document.documentElement.lang || "")
      .toLowerCase()
      .startsWith("sv");
  }

  function parseScoreOutOfFive(value) {
    const normalized = String(value || "").trim().replace(",", ".");
    const match = normalized.match(/([0-9]+(?:\.[0-9]+)?)\s*\/\s*5/);

    if (!match) {
      return null;
    }

    const parsed = Number.parseFloat(match[1]);
    return Number.isFinite(parsed)
      ? Math.max(0, Math.min(5, parsed))
      : null;
  }

  function formatScore(value, swedish) {
    return value.toLocaleString(swedish ? "sv-SE" : "en-US", {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1
    });
  }

  function injectStyles() {
    if (document.getElementById("team-extreme-tabs-styles")) {
      return;
    }

    const style = document.createElement("style");
    style.id = "team-extreme-tabs-styles";
    style.textContent = `
      .talena-team-page .team-extreme-comparison-row > [class*="col-"] {
        display: flex;
      }

      .talena-team-page .team-extreme-comparison-row > [class*="col-"] > .card {
        width: 100%;
        height: 100%;
      }

      .talena-team-page .team-extreme-card {
        display: flex;
        flex-direction: column;
      }

      .talena-team-page .team-extreme-card .card-body {
        display: flex;
        flex: 1 1 auto;
        flex-direction: column;
        min-height: 0;
      }

      .talena-team-page .team-extreme-tabs {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 0.3rem;
        padding: 0.24rem;
        border: 1px solid var(--talena-border);
        border-radius: 12px;
        background: var(--talena-surface-soft);
      }

      .talena-team-page .team-extreme-tab {
        min-height: 34px;
        padding: 0.42rem 0.65rem;
        border: 1px solid transparent;
        border-radius: 9px;
        background: transparent;
        color: var(--talena-text-muted);
        font-size: 0.63rem;
        font-weight: 680;
        transition:
          color var(--talena-transition-fast),
          border-color var(--talena-transition-fast),
          background-color var(--talena-transition-fast),
          box-shadow var(--talena-transition-fast);
      }

      .talena-team-page .team-extreme-tab:hover {
        color: var(--talena-ink);
      }

      .talena-team-page .team-extreme-tab.is-active {
        border-color: rgba(255,111,97,0.2);
        background: #fff;
        color: var(--talena-coral-strong);
        box-shadow: 0 2px 8px rgba(56,40,34,0.045);
      }

      .talena-team-page .team-extreme-tab:focus-visible {
        outline: 0;
        box-shadow: 0 0 0 3px rgba(255,111,97,0.11);
      }

      .talena-team-page .team-extreme-panels {
        display: flex;
        flex: 1 1 auto;
        min-height: 0;
      }

      .talena-team-page .team-extreme-panel {
        display: none;
        width: 100%;
      }

      .talena-team-page .team-extreme-panel.is-active {
        display: flex;
        flex: 1 1 auto;
        flex-direction: column;
      }

      .talena-team-page .team-extreme-panel .team-style-rank-list {
        display: flex;
        flex: 1 1 auto;
        flex-direction: column;
        justify-content: space-between;
        gap: 0.72rem;
        margin-top: 0.95rem !important;
        margin-bottom: 0;
      }

      .talena-team-page .team-style-bar-fill-min {
        background: linear-gradient(90deg, #d8cec6 0%, #b7a99e 100%);
      }

      .talena-team-page .team-style-bar-fill-min::after {
        background: #b7a99e;
      }

      @media (max-width: 991.98px) {
        .talena-team-page .team-extreme-comparison-row > [class*="col-"] {
          display: block;
        }

        .talena-team-page .team-extreme-panel .team-style-rank-list {
          justify-content: flex-start;
        }
      }
    `;
    document.head.appendChild(style);
  }

  function findComparisonRow(page) {
    return Array.from(page.querySelectorAll(".row.g-4.mb-4")).find(function (row) {
      const columns = Array.from(row.children).filter(function (child) {
        return child.classList.contains("col-lg-6");
      });

      if (columns.length !== 2) {
        return false;
      }

      const leftList = columns[0].querySelector(".team-style-rank-list");
      const rightTable = columns[1].querySelector("table.team-table");
      const headers = rightTable && rightTable.querySelectorAll("thead th");

      return Boolean(leftList && rightTable && headers && headers.length === 3);
    });
  }

  function readMinimumRows(table) {
    return Array.from(table.querySelectorAll("tbody tr"))
      .map(function (row) {
        const cells = row.querySelectorAll("td");
        if (cells.length < 3) {
          return null;
        }

        const label = (
          cells[0].querySelector(".fw-semibold")?.textContent || ""
        ).trim();
        const quadrant = (
          cells[0].querySelector(".text-muted")?.textContent || ""
        ).trim();
        const value = parseScoreOutOfFive(cells[2].textContent || "");

        if (!label || value === null) {
          return null;
        }

        return { label: label, quadrant: quadrant, value: value };
      })
      .filter(Boolean)
      .sort(function (a, b) {
        return b.value - a.value;
      });
  }

  function buildMinimumList(rows, swedish) {
    const list = document.createElement("div");
    list.className = "team-style-rank-list mt-0";

    rows.forEach(function (item) {
      const row = document.createElement("div");
      row.className = "team-style-rank-row";

      const width = Math.max(0, Math.min(100, (item.value / 5) * 100));
      row.innerHTML = `
        <div class="team-style-rank-label">
          <div class="fw-semibold"></div>
          <div class="text-muted small"></div>
        </div>
        <div class="team-style-bar-wrap">
          <div class="team-style-bar">
            <div class="team-style-bar-fill team-style-bar-fill-min" style="width:${width}%"></div>
          </div>
        </div>
        <div class="team-style-rank-score">${formatScore(item.value, swedish)} / 5</div>
      `;

      row.querySelector(".fw-semibold").textContent = item.label;
      row.querySelector(".text-muted").textContent = item.quadrant;
      list.appendChild(row);
    });

    return list;
  }

  function initTeamExtremeTabs() {
    const page = document.querySelector(".talena-team-page");
    if (!page || page.dataset.extremeTabsReady === "true") {
      return;
    }

    const comparisonRow = findComparisonRow(page);
    if (!comparisonRow) {
      return;
    }

    const columns = Array.from(comparisonRow.children).filter(function (child) {
      return child.classList.contains("col-lg-6");
    });
    const leftCard = columns[0].querySelector(".card");
    const rightTable = columns[1].querySelector("table.team-table");
    const header = leftCard && leftCard.querySelector(".card-header");
    const body = leftCard && leftCard.querySelector(".card-body");
    const maximumList = body && body.querySelector(".team-style-rank-list");
    const minimumRows = rightTable ? readMinimumRows(rightTable) : [];

    if (!leftCard || !header || !body || !maximumList || !minimumRows.length) {
      return;
    }

    injectStyles();

    const swedish = isSwedish();
    const copy = swedish
      ? {
          title: "Sammanvägda teamstilar",
          subtitle: "Växla mellan teamets högsta och lägsta observerade poäng för varje teamstil.",
          maximum: "Maxvärde",
          minimum: "Minvärde"
        }
      : {
          title: "Composite team styles",
          subtitle: "Switch between the highest and lowest observed score in the team for each style.",
          maximum: "Maximum",
          minimum: "Minimum"
        };

    const title = header.querySelector(".fw-semibold");
    const subtitle = header.querySelector(".text-muted");
    if (title) {
      title.textContent = copy.title;
    }
    if (subtitle) {
      subtitle.textContent = copy.subtitle;
    }

    comparisonRow.classList.add("team-extreme-comparison-row");
    leftCard.classList.add("team-extreme-card");
    maximumList.classList.add("team-extreme-rank-list");

    const minimumList = buildMinimumList(minimumRows, swedish);
    minimumList.classList.add("team-extreme-rank-list");

    const tabs = document.createElement("div");
    tabs.className = "team-extreme-tabs";
    tabs.setAttribute("role", "tablist");
    tabs.setAttribute("aria-label", copy.title);

    const maxButton = document.createElement("button");
    maxButton.type = "button";
    maxButton.className = "team-extreme-tab is-active";
    maxButton.textContent = copy.maximum;
    maxButton.setAttribute("role", "tab");
    maxButton.setAttribute("aria-selected", "true");

    const minButton = document.createElement("button");
    minButton.type = "button";
    minButton.className = "team-extreme-tab";
    minButton.textContent = copy.minimum;
    minButton.setAttribute("role", "tab");
    minButton.setAttribute("aria-selected", "false");

    tabs.append(maxButton, minButton);

    const panels = document.createElement("div");
    panels.className = "team-extreme-panels";

    const maxPanel = document.createElement("div");
    maxPanel.className = "team-extreme-panel is-active";
    maxPanel.setAttribute("role", "tabpanel");
    maxPanel.appendChild(maximumList);

    const minPanel = document.createElement("div");
    minPanel.className = "team-extreme-panel";
    minPanel.setAttribute("role", "tabpanel");
    minPanel.hidden = true;
    minPanel.appendChild(minimumList);

    panels.append(maxPanel, minPanel);
    body.replaceChildren(tabs, panels);

    function selectTab(mode) {
      const showMaximum = mode === "maximum";
      maxButton.classList.toggle("is-active", showMaximum);
      minButton.classList.toggle("is-active", !showMaximum);
      maxButton.setAttribute("aria-selected", showMaximum ? "true" : "false");
      minButton.setAttribute("aria-selected", showMaximum ? "false" : "true");
      maxPanel.classList.toggle("is-active", showMaximum);
      minPanel.classList.toggle("is-active", !showMaximum);
      maxPanel.hidden = !showMaximum;
      minPanel.hidden = showMaximum;
    }

    maxButton.addEventListener("click", function () {
      selectTab("maximum");
    });
    minButton.addEventListener("click", function () {
      selectTab("minimum");
    });

    page.dataset.extremeTabsReady = "true";
  }

  function initTeamInsightSources() {
    const sv = (document.documentElement.lang || "").toLowerCase().startsWith("sv");
    const t = (s,e) => sv ? s : e;
    const make = (tag, value, cls) => {
      const node = document.createElement(tag);
      if (value) node.textContent = value;
      if (cls) node.className = cls;
      return node;
    };
    document.querySelectorAll("[data-team-insight-type]").forEach(card => {
      const menu = card.querySelector("[data-team-insight-menu]");
      const button = card.querySelector("[data-team-insight-sources]");
      if (!menu || !button || menu.dataset.bound) return;
      menu.dataset.bound = "true";
      try { card.teamInsightSources = JSON.parse(card.querySelector('script[type="application/json"]')?.textContent || "null"); }
      catch (_) { card.teamInsightSources = null; }
      button.addEventListener("click", () => {
        menu.open = false;
        const dialog = make("dialog", "", "team-insight-source-dialog");
        const header = make("header");
        const close = make("button", "×", "team-insight-source-close");
        close.type = "button";
        close.setAttribute("aria-label", t("Stäng","Close"));
        close.addEventListener("click", () => dialog.close());
        header.append(close, make("div",t("AI-TRANSPARENS","AI TRANSPARENCY"),"team-insight-source-kicker"),make("h2",t("Underlag för AI-insikten","Sources for the AI insight")),make("p",card.querySelector("h3").textContent,"team-insight-source-subtitle"));
        dialog.append(header);
        dialog.setAttribute("aria-label",t("Underlag för AI-insikten","Sources for the AI insight"));
        const data = card.teamInsightSources;
        const addSource = (name, description, detail) => {
          const box = make("section","","team-insight-source-card");
          box.append(make("strong",name),make("p",description));
          if (detail) box.append(make("div",detail,"team-insight-source-detail"));
          dialog.append(box);
        };
        if (data?.version === 1) {
          if (data.goals?.length) addSource(t("Teamets mål","Team goals"),t("Målen som valts för teamet vid genereringen.","The goals selected for the team at generation."),data.goals.join(" · "));
          if (data.has_description) addSource(t("Teambeskrivning","Team description"),t("Teamets sparade beskrivning vid genereringen.","The saved team description at generation."));
          if (data.has_context) addSource(t("Teamets kontext","Team context"),t("Den sparade teamkontexten vid genereringen.","The saved team context at generation."));
          addSource(t("Sammanställda teamstilsresultat","Aggregated team style results"),t("Medelvärden per teamstil och antal personer med resultat för respektive stil.","Average scores and number of members with results per style."),t("Antal teamstilar: ","Number of styles: ")+data.style_count);
          addSource(t("Tillgängligt testunderlag","Available assessment data"),t("Antal teammedlemmar med och utan användbara resultat.","Number of team members with and without usable results."),data.result_count+" / "+data.member_count+" "+t("med resultat","with results"));
          if (data.individual_communication) addSource(t("Kommunikationsmönster från individuella teamprofiler","Communication patterns from individual team profiles"),t("Anonymiserad sammanställning av kommunikationstendenser och hur vanligt förekommande olika stilpreferenser är i teamet.","Anonymous summary of communication tendencies and prevalence of style preferences in the team."));
          if (data.individual_team_style_results) addSource(t("Individuella teamrollsresultat","Individual team-style results"),t("Anonymiserade resultat skickades med separat för varje teammedlem. Personer utan användbara resultat får inga individanpassade slutsatser.","Anonymous results were sent separately for each team member. No person-specific conclusions are made for members without usable results."),data.members_with_individual_team_style_results+" / "+data.member_count+" "+t("med individuella resultat","with individual results"));
          if (data.prompt_key) addSource(t("Samarbetsprompt","Collaboration prompt"),t("Promptnyckeln och den sparade promptversion som användes vid genereringen.","The prompt key and saved prompt version used for generation."),[data.prompt_key,data.prompt_revision].filter(Boolean).join(" · "));
        } else {
          dialog.append(make("p",t("Detaljerat underlag saknas för denna tidigare genererade insikt. Generera insikten igen för att registrera underlaget.","Detailed sources are unavailable for this earlier insight. Regenerate it to record the sources.")));
        }
        const stamp = card.querySelector("[data-team-insight-generated]")?.textContent;
        if(stamp) dialog.append(make("p",stamp,"team-insight-source-footnote"));
        dialog.append(make("p",t("Visar registrerat underlag vid genereringen, inte vilka slutsatser modellen drog från varje källa.","Shows recorded inputs at generation, not the conclusions the model drew from each source."),"team-insight-source-footnote"));
        document.body.append(dialog);
        dialog.addEventListener("close",()=>{dialog.remove();menu.querySelector("summary")?.focus();},{once:true});
        dialog.showModal();
      });
      menu.addEventListener("keydown",event=>{if(event.key==="Escape"&&menu.open){menu.open=false;menu.querySelector("summary")?.focus();}});
    });
    document.addEventListener("click",event=>document.querySelectorAll("[data-team-insight-menu][open]").forEach(menu=>{if(!menu.contains(event.target))menu.open=false;}));
  }

  function initTeamAIInsights() {
    const forms = Array.from(
      document.querySelectorAll("[data-team-ai-insight-form]")
    );

    initTeamInsightSources();
    document.querySelectorAll(
      '[data-team-insight-type="collaboration"] .team-insight-copy'
    ).forEach(function (content) {
      renderTeamCollaborationInsight(content, content.innerText || content.textContent);
    });
    if (!forms.length) {
      return;
    }

    async function generateInsight(form) {
      const button = form.querySelector('button[type="submit"]');
      const card = form.closest(".team-insight-card");
      let status = card.querySelector("[data-team-insight-status]");

      if (!status) {
        status = document.createElement("p");
        status.className = "small text-muted mb-2";
        status.dataset.teamInsightStatus = "";
        const content = card.querySelector(".team-insight-copy");
        if (content) {
          content.insertAdjacentElement("beforebegin", status);
        } else {
          card.appendChild(status);
        }
      }

      if (button.disabled) return false;
      const menu = card.querySelector("[data-team-insight-menu]");
      if (menu) menu.open = false;
      card.classList.add("is-generating");
      const originalLabel = button.textContent.trim();
      button.disabled = true;
      button.setAttribute("aria-busy", "true");
      status.hidden = false;
      status.textContent = form.dataset.loadingLabel || "Updating…";

      try {
        const response = await fetch(form.action, {
          method: "POST",
          body: new FormData(form),
          credentials: "same-origin",
          headers: {
            Accept: "application/json",
            "X-Requested-With": "XMLHttpRequest",
          },
        });
        const result = await response.json();

        if (!response.ok || !result.ok) {
          throw new Error(result.message || form.dataset.errorLabel);
        }

        let content = card.querySelector(".team-insight-copy");
        if (!content) {
          content = document.createElement("div");
          content.className = "team-insight-copy";
          status.insertAdjacentElement("afterend", content);
        }
        if (card.dataset.teamInsightType === "collaboration") {
          const structured = renderTeamCollaborationInsight(
            content,
            result.content || ""
          );
          if (!structured) content.textContent = result.content || "";
        } else {
          content.textContent = result.content || "";
        }
        card.teamInsightSources = result.sources || null;
        const sourceButton = card.querySelector("[data-team-insight-sources]");
        if (sourceButton) sourceButton.disabled = false;

        status.hidden = true;
        status.textContent = "";

        const staleBadge = card.querySelector(".team-insight-actions .bg-warning-subtle");
        staleBadge?.remove();

        let generated = card.querySelector("[data-team-insight-generated]");
        if (!generated) {
          generated = document.createElement("p");
          generated.className = "small text-muted mt-3 mb-0";
          generated.dataset.teamInsightGenerated = "";
          content.insertAdjacentElement("afterend", generated);
        }
        const generatedDate = result.generated_at
          ? new Date(result.generated_at)
          : new Date();
        const formattedDate = Number.isNaN(generatedDate.getTime())
          ? ""
          : new Intl.DateTimeFormat(document.documentElement.lang || undefined, {
              dateStyle: "short",
              timeStyle: "short",
            }).format(generatedDate);
        generated.textContent = [form.dataset.generatedLabel, formattedDate]
          .filter(Boolean)
          .join(" ");

        form.dataset.autoGenerate = "false";
        button.disabled = false;
        button.removeAttribute("aria-busy");
        if (!button.classList.contains("team-insight-refresh")) {
          const label = button.querySelector("span");
          if (label) label.textContent = form.dataset.regenerateLabel || originalLabel;
          else button.textContent = form.dataset.regenerateLabel || originalLabel;
        }
        return true;
      } catch (error) {
        status.hidden = false;
        status.textContent =
          error.message || form.dataset.errorLabel || originalLabel;
        button.disabled = false;
        button.removeAttribute("aria-busy");
        return false;
      } finally {
        card.classList.remove("is-generating");
      }
    }

    const automaticForms = [];
    forms.forEach(function (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        generateInsight(form);
      });

      if (form.dataset.autoGenerate !== "true") {
        return;
      }

      automaticForms.push(form);
    });

    automaticForms.forEach(generateInsight);
  }

  function renderTeamCollaborationInsight(content, rawContent) {
    function cleanLine(value) {
      return String(value || "")
        .trim()
        .replace(/\\([*#._-])/g, "$1")
        .replace(/^#{1,6}\s*/, "")
        .replace(/^>\s*/, "")
        .replace(/\*\*/g, "")
        .replace(/__/g, "")
        .trim();
    }

    const lines = String(rawContent || "").replace(/\r\n?/g, "\n").split("\n");
    const sections = [];
    let currentSection = null;
    let currentTopic = null;
    let currentPerson = null;
    let currentPersonTopic = null;

    lines.forEach(function (rawLine) {
      const line = cleanLine(rawLine);
      const topMatch = line.match(/^(?:OUTPUT\s*\d+\s*[–—-]\s*)?(Teamet som helhet|The team as a whole|Individuella teambidrag|Individual contributions)\s*:?$/i);
      if (topMatch) {
        currentSection = {
          kind: /^(Teamet som helhet|The team as a whole)$/i.test(topMatch[1]) ? "team" : "individuals",
          title: topMatch[1],
          intro: [],
          topics: [],
          people: []
        };
        sections.push(currentSection);
        currentTopic = null;
        currentPerson = null;
        currentPersonTopic = null;
        return;
      }
      if (!currentSection) return;

      if (currentSection.kind === "team") {
        const topicMatch = line.match(/^([1-4])[.)]\s+(.+)$/);
        if (topicMatch) {
          currentTopic = { number: topicMatch[1], title: cleanLine(topicMatch[2]), lines: [] };
          currentSection.topics.push(currentTopic);
          return;
        }
        if (!line) {
          if (currentTopic) currentTopic.lines.push("");
          else currentSection.intro.push("");
        } else if (currentTopic) {
          currentTopic.lines.push(rawLine);
        } else {
          currentSection.intro.push(rawLine);
        }
        return;
      }

      const personMatch = line.match(/^(Person\s+\d+)(?:\s*[·—:-]\s*(.+))?$/i);
      if (personMatch) {
        currentPerson = {
          title: [personMatch[1], personMatch[2]].filter(Boolean).join(" · "),
          number: personMatch[1].match(/\d+/)?.[0] || "",
          topics: [],
          lines: []
        };
        currentSection.people.push(currentPerson);
        currentPersonTopic = null;
        return;
      }

      const subsectionMatch = line.match(/^(Vad profilen visar|What the profile shows|Bidrag i gruppen|Contribution to the team|Att vara uppmärksam på|What to be aware of|Så används personens preferenser bäst|How to make best use of this person's preferences)\s*:?(?:\s+(.*))?$/i);
      if (currentPerson && subsectionMatch) {
        currentPersonTopic = { title: subsectionMatch[1], lines: [] };
        if (subsectionMatch[2]) currentPersonTopic.lines.push(subsectionMatch[2]);
        currentPerson.topics.push(currentPersonTopic);
        return;
      }
      if (currentPersonTopic) currentPersonTopic.lines.push(rawLine);
      else if (currentPerson) currentPerson.lines.push(rawLine);
      else currentSection.intro.push(rawLine);
    });

    const teamSection = sections.find(section => section.kind === "team");
    const individualSection = sections.find(section => section.kind === "individuals");
    if (!teamSection || !individualSection) return false;

    function appendInline(parent, value) {
      const text = String(value || "").replace(/\\([*._-])/g, "$1");
      const pattern = /\*\*(.+?)\*\*|__(.+?)__/g;
      let cursor = 0;
      let match;
      while ((match = pattern.exec(text))) {
        if (match.index > cursor) parent.appendChild(document.createTextNode(text.slice(cursor, match.index)));
        const strong = document.createElement("strong");
        strong.textContent = match[1] || match[2];
        parent.appendChild(strong);
        cursor = pattern.lastIndex;
      }
      if (cursor < text.length) parent.appendChild(document.createTextNode(text.slice(cursor)));
    }

    function appendRichText(container, sourceLines) {
      const lines = sourceLines.map(line => String(line || "").replace(/\\([*._-])/g, "$1").trim());
      let paragraph = [];
      let list = null;
      let listKind = "";

      function flushParagraph() {
        if (!paragraph.length) return;
        const p = document.createElement("p");
        p.className = "team-insight-copy__paragraph";
        appendInline(p, paragraph.join(" "));
        container.appendChild(p);
        paragraph = [];
      }

      function closeList() {
        if (list) {
          container.appendChild(list);
          list = null;
          listKind = "";
        }
      }

      lines.forEach(function (line) {
        if (!line) {
          flushParagraph();
          closeList();
          return;
        }
        const unordered = line.match(/^(?:[-*•])\s+(.+)$/);
        const ordered = line.match(/^\d+[.)]\s+(.+)$/);
        if (unordered || ordered) {
          flushParagraph();
          const kind = ordered ? "ol" : "ul";
          if (!list || listKind !== kind) {
            closeList();
            list = document.createElement(kind);
            list.className = "team-insight-list";
            listKind = kind;
          }
          const item = document.createElement("li");
          appendInline(item, (unordered || ordered)[1]);
          list.appendChild(item);
          return;
        }
        closeList();
        paragraph.push(line);
      });
      flushParagraph();
      closeList();
    }

    function sectionHeading(section, fallbackSv, fallbackEn) {
      const heading = document.createElement("h4");
      const swedish = (document.documentElement.lang || "").toLowerCase().startsWith("sv");
      heading.textContent = swedish ? fallbackSv : fallbackEn;
      section.appendChild(heading);
    }

    content.replaceChildren();
    const team = document.createElement("section");
    team.className = "team-insight-content-section team-insight-content-section--team";
    sectionHeading(team, "Teamet som helhet", "The team as a whole");

    if (teamSection.intro.some(line => String(line).trim())) {
      const intro = document.createElement("div");
      intro.className = "team-insight-team-intro";
      appendRichText(intro, teamSection.intro);
      team.appendChild(intro);
    }

    const topicGrid = document.createElement("div");
    topicGrid.className = "team-insight-topic-grid";
    teamSection.topics.forEach(function (topic) {
      const card = document.createElement("article");
      card.className = "team-insight-topic-card";
      const heading = document.createElement("h5");
      const number = document.createElement("span");
      number.className = "team-insight-topic-number";
      number.textContent = topic.number;
      const title = document.createElement("span");
      title.textContent = topic.title;
      heading.append(number, title);
      card.appendChild(heading);
      appendRichText(card, topic.lines);
      topicGrid.appendChild(card);
    });
    if (teamSection.topics.length) team.appendChild(topicGrid);
    content.appendChild(team);

    const individuals = document.createElement("section");
    individuals.className = "team-insight-content-section team-insight-content-section--individuals";
    sectionHeading(individuals, "Individuella teambidrag", "Individual contributions");
    if (individualSection.intro.some(line => String(line).trim())) {
      const intro = document.createElement("div");
      intro.className = "team-insight-team-intro";
      appendRichText(intro, individualSection.intro);
      individuals.appendChild(intro);
    }

    const swedish = (document.documentElement.lang || "").toLowerCase().startsWith("sv");
    individualSection.people.forEach(function (entry) {
      const details = document.createElement("details");
      details.className = "team-member-profile-item team-insight-person";
      const summary = document.createElement("summary");
      const person = document.createElement("div");
      person.className = "team-member-profile-person";
      const badge = document.createElement("span");
      badge.className = "team-person-badge";
      badge.setAttribute("aria-hidden", "true");
      badge.textContent = entry.number;
      const name = document.createElement("div");
      name.className = "team-member-profile-name";
      name.textContent = entry.title;
      person.append(badge, name);

      const action = document.createElement("div");
      action.className = "team-member-profile-action";
      const actionLabel = document.createElement("span");
      actionLabel.className = "team-member-profile-action-label";
      actionLabel.textContent = swedish ? "Visa bidrag" : "View contribution";
      const chevron = document.createElement("span");
      chevron.className = "team-guide-chevron";
      chevron.setAttribute("aria-hidden", "true");
      chevron.textContent = "⌄";
      action.append(actionLabel, chevron);
      summary.append(person, action);
      details.appendChild(summary);
      details.addEventListener("toggle", function () {
        actionLabel.textContent = details.open
          ? (swedish ? "Dölj bidrag" : "Hide contribution")
          : (swedish ? "Visa bidrag" : "View contribution");
      });

      const personContent = document.createElement("div");
      personContent.className = "team-insight-person__content";
      if (entry.topics.length) {
        entry.topics.forEach(function (topic) {
          const topicCard = document.createElement("section");
          topicCard.className = "team-insight-person-topic";
          const heading = document.createElement("h5");
          heading.textContent = cleanLine(topic.title);
          topicCard.appendChild(heading);
          appendRichText(topicCard, topic.lines);
          personContent.appendChild(topicCard);
        });
      } else {
        appendRichText(personContent, entry.lines);
      }
      details.appendChild(personContent);
      individuals.appendChild(details);
    });
    content.appendChild(individuals);
    content.dataset.teamInsightStructured = "true";
    return true;
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initTeamExtremeTabs, { once: true });
    document.addEventListener("DOMContentLoaded", initTeamAIInsights, { once: true });
  } else {
    initTeamExtremeTabs();
    initTeamAIInsights();
  }
})();
