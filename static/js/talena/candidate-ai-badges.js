(function () {
  "use strict";

  // Explicit data provenance: each output selector refers to an AI response
  // field or an AI-generated question, never a heading keyword or a chart.
  // Candidate reports, static test interpretations and interviewer notes have
  // no corresponding rules, so they cannot be marked by this code.
  const RULES = [
    ["[data-overview-interpretation-card]", "[data-overview-interpretation-title]", "[data-overview-interpretation-content]"],
    ["[data-personality-ai-root] .personality-interpretation__overall", ".purpose-fit-section-title", "[data-personality-ai-interpretation]"],
    ["[data-motivation-ai-root] .purpose-fit-section", ".purpose-fit-section-title", "[data-motivation-ai-interpretation]"],
    ["[data-cognitive-interpretation-root] .purpose-fit-section", ".purpose-fit-section-title", "[data-cognitive-ai-interpretation]"],
    ["[data-pre-interview-content] > .purpose-fit-section:first-child", ".purpose-fit-section-title", "[data-pre-interview-overall-synthesis]"],
    ["[data-post-interview-content] > .purpose-fit-section:first-child", ".purpose-fit-section-title", ".purpose-fit-summary"],
    ["[data-personality-ai-dynamics-section]", ".purpose-fit-section-title", "[data-personality-ai-dynamics]"],
    ["[data-personality-ai-motivation-section]:not([data-personality-ai-motivation-missing])", ".purpose-fit-section-title", "[data-personality-ai-motivation-interaction]"],
    ["[data-personality-ai-supportive-section]", ".purpose-fit-section-title", "[data-personality-ai-supportive] li"],
    ["[data-personality-ai-explore-section]", ".purpose-fit-section-title", "[data-personality-ai-explore] li"],
    ["[data-motivation-ai-expectation-section]", ".purpose-fit-section-title", "[data-motivation-ai-expectation]"],
    ["[data-motivation-ai-engagement-section]", ".purpose-fit-section-title", "[data-motivation-ai-engagement] li"],
    ["[data-motivation-ai-clarify-section]", ".purpose-fit-section-title", "[data-motivation-ai-clarify] li"],
    ["[data-cognitive-ai-considerations-section]", ".purpose-fit-section-title", "[data-cognitive-ai-considerations] li"],
  ];
  const BADGE_CLASS = "talena-ai-generated-badge";
  const ROW_CLASS = "talena-ai-title-row";

  function isSwedish() {
    return (document.documentElement.lang || "").toLowerCase().startsWith("sv");
  }

  function label(_assisted) {
    // Provenance stays AI-generated even when a user subsequently edits it.
    // Editing details belong in the explanation, never in a second badge label.
    return isSwedish() ? "AI-genererat" : "AI-generated";
  }

  function setLabel(badge, assisted) {
    const value = label(assisted);
    const nextText = "✦ " + value;
    if (badge.textContent !== nextText) badge.textContent = nextText;
    if (badge.getAttribute("aria-label") !== value) badge.setAttribute("aria-label", value);
    const lang = isSwedish() ? "sv" : "en";
    if (badge.getAttribute("lang") !== lang) badge.setAttribute("lang", lang);
  }

  function findRuleOutput(root, selector) {
    try {
      return root.querySelector(selector);
    } catch (_error) {
      return null;
    }
  }

  function hasGeneratedText(element) {
    if (!element || element.closest("[hidden], .d-none")) return false;
    if (element.classList?.contains("after-interview-tab-empty")) return false;
    return Boolean((element.textContent || "").trim());
  }

  function setBadge(heading, visible, assisted) {
    if (!heading) return;
    let row = heading.parentElement;
    if (!row || !row.classList.contains(ROW_CLASS)) {
      if (!visible) return;
      row = document.createElement("div");
      row.className = ROW_CLASS;
      heading.parentNode.insertBefore(row, heading);
      row.appendChild(heading);
    }
    let badge = row.querySelector(":scope > ." + BADGE_CLASS);
    if (!badge && visible) {
      badge = document.createElement("span");
      badge.className = BADGE_CLASS;
      row.appendChild(badge);
    }
    if (badge) {
      if (badge.hidden !== !visible) badge.hidden = !visible;
      if (visible) setLabel(badge, assisted);
    }
    return badge;
  }

  // #428: explain the *scope* of the one Personality AI badge. Other
  // headings retain the shared badge without a second tooltip system.
  let personalityHelpSequence = 0;
  const personalityHelpCopy = {
    sv: {
      generated: "Denna text är AI-genererad och avsedd som stöd för förståelse och vidare samtal. Granska alltid innehållet och använd det inte som en färdig bedömning eller rekommendation.",
      assisted: "Avsnittets AI-genererade texter har redigerats manuellt. Granska alltid innehållet och använd det inte som en färdig bedömning eller rekommendation.",
      scope: "AI-märkningen gäller personlighetsavsnittets sammanfattningar och de genererade Tips för trivsel. Färdighet och Motivation visar testresultat och fasta råd, inte AI-genererad text.",
      show: "Visa information om AI-texten i Personlighet",
    },
    en: {
      generated: "This text is AI-generated and intended to support understanding and further discussion. Always review the content and do not use it as a final assessment or recommendation.",
      assisted: "AI-generated text in this section has been manually edited. Always review the content and do not use it as a final assessment or recommendation.",
      scope: "The AI label covers the Personality summaries and generated Wellbeing tips. Skills and Motivation show test results and fixed guidance, not AI-generated text.",
      show: "Show information about AI text in Personality",
    },
  };
  function attachPersonalityHelp(badge, assisted) {
    if (!badge) return;
    const row = badge.parentElement;
    if (row && !row.classList.contains("talena-ai-title-row--personality-help")) row.classList.add("talena-ai-title-row--personality-help");
    const copy = isSwedish() ? personalityHelpCopy.sv : personalityHelpCopy.en;
    let tip = row?.querySelector(":scope > .talena-ai-personality-help");
    if (!tip) {
      tip = document.createElement("span");
      tip.className = "talena-ai-personality-help";
      tip.id = "talena-ai-personality-help-" + (++personalityHelpSequence);
      tip.setAttribute("role", "tooltip");
      row.appendChild(tip);
    }
    const info = copy.generated + " " +
      (assisted ? copy.assisted + " " : "") + copy.scope;
    if (tip.textContent !== info) tip.textContent = info;
    badge.dataset.personalityAiHelp = "true";
    badge.tabIndex = 0;
    badge.setAttribute("role", "button");
    badge.setAttribute("aria-describedby", tip.id);
    badge.setAttribute("aria-label", label(assisted) + ". " + copy.show);
    badge.setAttribute("aria-expanded", String(badge.dataset.helpOpen === "true"));
    if (badge.dataset.personalityAiHelpBound === "true") return;
    badge.dataset.personalityAiHelpBound = "true";
    const toggle = () => {
      const opened = badge.dataset.helpOpen !== "true";
      badge.dataset.helpOpen = String(opened);
      badge.setAttribute("aria-expanded", String(opened));
    };
    badge.addEventListener("click", toggle);
    badge.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        badge.dataset.helpOpen = "false";
        badge.setAttribute("aria-expanded", "false");
      } else if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        toggle();
      }
    });
    badge.addEventListener("blur", () => {
      badge.dataset.helpOpen = "false";
      badge.setAttribute("aria-expanded", "false");
    });
  }

  function removeLegacyKickers(root) {
    // Only old AI-specific labels immediately beside an AI heading, not
    // category labels on unrelated content such as test-result cards.
    root.querySelectorAll(".insight-summary-kicker").forEach((kicker) => {
      if (/AI-generated insight|AI-supported questions|AI-genererad insikt|AI-frågor/i.test(kicker.textContent || "")) {
        if (!kicker.hidden) kicker.hidden = true;
        if (kicker.getAttribute("aria-hidden") !== "true") kicker.setAttribute("aria-hidden", "true");
      }
    });
  }

  function attachOverviewSources(card, badge, output) {
    const isOverview = card.matches("[data-overview-interpretation-card]");
    const isQuestion = card.hasAttribute("data-interview-source-area");
    const personalityRoot = card.matches(".personality-interpretation__overall") ? card.closest("[data-personality-ai-root]") : null;
    const motivationRoot = output.matches("[data-motivation-ai-interpretation]") ? card.closest("[data-motivation-ai-root]") : null;
    const cognitiveRoot = output.matches("[data-cognitive-ai-interpretation]") ? card.closest("[data-cognitive-interpretation-root]") : null;
    const areaRoot = personalityRoot || motivationRoot || cognitiveRoot;
    if ((!isOverview && !areaRoot && !isQuestion) || !badge) return;
    const host = areaRoot || card;
    let control = host.querySelector("[data-overview-sources-control]");
    if (!control) {
      control = document.createElement("button");
      control.type = "button";
      control.dataset.overviewSourcesControl = "";
      control.style.cssText = "display:inline-flex;align-items:center;gap:.45rem;align-self:flex-start;margin:.75rem 0;padding:.45rem .7rem;border:1px solid #e6dfda;border-radius:8px;background:#fff;color:var(--talena-coral-strong,#a84940);font:inherit;font-size:.78rem;font-weight:600;cursor:pointer;";
      control.textContent = isSwedish() ? "ⓘ  Visa underlag" : "ⓘ  View sources";
      control.setAttribute("aria-haspopup", "dialog");
      if (areaRoot) {
        const refresh = areaRoot.querySelector("[data-personality-ai-regenerate], [data-motivation-ai-regenerate], [data-cognitive-interpretation-regenerate]");
        control.classList.add("talena-personality-source-control");
        if (refresh) refresh.before(control);
        else output.after(control);
      } else {
        output.after(control);
      }

      const dialog = document.createElement("dialog");
      dialog.className = "talena-question-refresh-dialog talena-overview-source-dialog";
      dialog.style.cssText = "box-sizing:border-box;width:min(540px,calc(100vw - 32px));max-width:calc(100vw - 32px);max-height:85vh;max-height:85dvh;overflow:auto;overscroll-behavior:contain;padding:0;border:1px solid #e6dfda;border-radius:18px;background:#fff;color:#25211f;box-shadow:0 24px 80px #29201c33;";
      const header = document.createElement("div");
      header.style.cssText = "display:flex;align-items:flex-start;justify-content:space-between;gap:1rem;padding:1.5rem 1.5rem 1.1rem;border-bottom:1px solid #eee9e5;";
      const titles = document.createElement("div");
      const kicker = document.createElement("div");
      kicker.style.cssText = "color:#a84940;font-size:.68rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;margin-bottom:.35rem;";
      kicker.textContent = isSwedish() ? "AI-transparens" : "AI transparency";
      const title = document.createElement("h2");
      title.style.cssText = "font-size:1.25rem;font-weight:700;margin:0;";
      title.textContent = isQuestion ? (isSwedish() ? "Underlag för intervjufrågan" : "Sources for the interview question") : (isSwedish() ? "Underlag för AI-insikten" : "Sources for the AI insight");
      title.id = "talena-overview-sources-" + (++personalityHelpSequence);
      dialog.setAttribute("aria-labelledby", title.id);
      const subtitle = document.createElement("div");
      subtitle.style.cssText = "font-size:.8rem;color:#756e69;margin-top:.35rem;";
      subtitle.textContent = isQuestion ? (isSwedish() ? "Inför intervju · AI-genererad fråga" : "Prepare for interview · AI-generated question") : personalityRoot
        ? (isSwedish() ? "Personlighet · Samtliga AI-insikter" : "Personality · All AI insights")
        : motivationRoot ? (isSwedish() ? "Motivation · Samtliga AI-insikter" : "Motivation · All AI insights")
        : cognitiveRoot ? (isSwedish() ? "Färdighet · Samtliga AI-insikter" : "Skills · All AI insights")
        : (card.querySelector("[data-overview-interpretation-title]")?.textContent.trim() || "");
      titles.append(kicker, title, subtitle);
      const close = document.createElement("button");
      close.type = "button";
      close.style.cssText = "border:1px solid #e6dfda;border-radius:9px;background:#fff;width:34px;height:34px;font-size:1.25rem;line-height:1;flex-shrink:0;cursor:pointer;";
      close.textContent = "×";
      close.setAttribute("aria-label", isSwedish() ? "Stäng" : "Close");
      close.addEventListener("click", () => dialog.close());
      header.append(titles, close);
      const panel = document.createElement("div");
      panel.style.cssText = "padding:1.25rem 1.5rem 1.5rem;font-size:.85rem;";
      panel.setAttribute("role", "status");
      dialog.append(header, panel);
      host.append(dialog);
      dialog.addEventListener("close", () => { if (control.isConnected) (host.querySelector("[data-overview-actions] > summary") || control).focus({preventScroll:true}); });
      dialog.addEventListener("click", event => {
        if (event.target !== dialog) return;
        const bounds = dialog.getBoundingClientRect();
        if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) dialog.close();
      });
      control.addEventListener("click", async () => {
        if (dialog.open) return;
        dialog.showModal();
        const sv = isSwedish();
        const unavailable = isQuestion ? (sv ? "Underlag för denna fråga är inte fullständigt registrerat. Uppdatera frågan för att registrera nytt underlag." : "Sources for this question were not fully recorded. Regenerate the question to record new sources.") : sv
          ? "Underlag för denna generering är inte fullständigt registrerat. Uppdatera tolkningen för att registrera nytt underlag."
          : "Sources for this generation were not fully recorded. Regenerate the interpretation to record new sources.";
        const workspace = card.closest("[data-candidate-insights-workspace]");
        const root = workspace?.querySelector("[data-combined-questions-root]");
        const url = root?.dataset.refreshUrl;
        if (!url) { panel.textContent = unavailable; return; }
        panel.textContent = sv ? "Hämtar underlag…" : "Loading sources…";
        try {
          const endpoint = new URL(url, window.location.origin);
          if (isQuestion) {
            endpoint.searchParams.set("question_sources", card.dataset.interviewSourceArea);
            endpoint.searchParams.set("index", card.dataset.interviewSourceIndex);
          } else endpoint.searchParams.set("overview_sources", personalityRoot ? "personality" : motivationRoot ? "motivation" : cognitiveRoot ? "cognitive" : card.dataset.overviewInterpretationCard);
          const response = await fetch(endpoint, {credentials: "same-origin", headers: {"X-Requested-With": "XMLHttpRequest"}});
          if (!response.ok) throw new Error("Sources unavailable");
          const data = await response.json();
          if (!data.available || !data.sources?.groups?.length ||
              data.interpretation?.trim() !== output.textContent.trim() ||
              (isQuestion && (data.why?.trim() !== (card.querySelector(".personality-question-card__detail--why .personality-question-card__detail-text")?.textContent.trim() || "") || data.listen_for?.trim() !== (card.querySelector(".personality-question-card__detail--listen .personality-question-card__detail-text")?.textContent.trim() || "")))) {
            panel.textContent = unavailable;
            return;
          }
          const labels = sv ? {
            personality_summary: "Resultatsammanfattning",
            personality_scores: "Personlighet: testresultat",
            selected_traits: "AI:s tolkning av rollkontexten",
            personality_indicators: "Personlighetsindikatorer",
            general_notes: "Allmänna intervjuanteckningar",
            question_notes: "Sparade intervjusvar och anteckningar",
            motivation: "Motivationsfaktorer",
            cognitive: "Färdighetsresultat (percentiler)",
            context: "Projektets rollkontext",
            purpose: "Projektets syfte",
            verbal: "Verbalt", logical: "Logiskt", numerical: "Numeriskt",
          } : {
            personality_summary: "Results summary",
            personality_scores: "Personality: assessment results",
            selected_traits: "AI’s interpretation of the role context",
            personality_indicators: "Personality indicators",
            general_notes: "General interview notes",
            question_notes: "Saved interview answers and notes",
            motivation: "Motivation factors",
            cognitive: "Skills results (percentiles)",
            context: "Project role context",
            purpose: "Project purpose",
            verbal: "Verbal", logical: "Logical", numerical: "Numerical",
          };
          const heading = document.createElement("strong");
          heading.textContent = sv ? "Källor vid genereringen" : "Sources at generation";
          heading.style.cssText = "display:block;font-size:.8rem;margin-bottom:.7rem;";
          const list = document.createElement("ul");
          list.style.cssText = "list-style:none;padding:0;margin:0 0 1rem;display:grid;gap:.5rem;";
          for (const group of data.sources.groups) {
            if (!labels[group.key]) continue;
            const item = document.createElement("li");
            item.style.cssText = "padding:.7rem .8rem;border:1px solid #ebe5e0;border-radius:10px;background:#fff;";
            const disclosure = document.createElement("details");
            disclosure.className = "talena-ai-source-group";
            const summary = document.createElement("summary");
            summary.style.cssText = "display:flex;align-items:flex-start;gap:.7rem;cursor:pointer;list-style-position:inside;";
            const icon = document.createElement("span");
            icon.setAttribute("aria-hidden", "true");
            icon.style.cssText = "display:grid;place-items:center;flex:0 0 30px;height:30px;border-radius:8px;background:#f8eae6;color:#a84940;font-size:1rem;";
            icon.textContent = ({context:"▤",purpose:"◎",general_notes:"☷",question_notes:"☷",cognitive:"▥",motivation:"✦",personality_summary:"◈",personality_scores:"◈",personality_indicators:"◈"})[group.key] || "•";
            const body = document.createElement("span");
            body.style.cssText = "flex:1;min-width:0;font-weight:600;padding-top:.25rem;";
            body.textContent = labels[group.key];
            summary.append(icon, body);
            let count = null;
            if (Number.isInteger(group.count)) {
              count = document.createElement("span");
              count.style.cssText = "border-radius:999px;background:#f3e5e0;color:#934d42;padding:.2rem .55rem;font-size:.72rem;font-weight:600;";
              count.textContent = String(group.count);
              summary.append(count);
            }
            const chevron = document.createElement("span");
            chevron.setAttribute("aria-hidden", "true");
            chevron.textContent = "⌄";
            chevron.style.cssText = "padding:0 .2rem;font-size:1rem;";
            summary.append(chevron);
            disclosure.addEventListener("toggle", () => { chevron.textContent = disclosure.open ? "⌃" : "⌄"; });
            disclosure.append(summary);
            const content = document.createElement("div");
            content.style.cssText = "margin:.7rem 0 0 2.4rem;font-weight:400;font-size:.78rem;color:#514c49;line-height:1.55;overflow-wrap:anywhere;";
            const descriptions = sv ? {
              personality_summary: "Kandidatspecifika resultatsammanfattningar för personlighetsdragen.",
              personality_scores: "Personlighetsdrag och STEN-resultat som ingick i anropet.",
              selected_traits: "Här visas de personlighetsdrag som prioriterats utifrån rollen och motiveringarna som följde med till AI:n.",
              personality_indicators: "Indikatorer och tillhörande tolkningstext som ingick i anropet.",
              general_notes: "Det allmänna intervjuunderlaget ingick.",
              question_notes: "Sparade svar med tillhörande intervjufrågor ingick.",
              context: "Rollkontexten som var sparad vid genereringen ingick.",
              purpose: "Syftet som var valt vid genereringen.",
              motivation: "Motivationsfaktorerna i den ordning och med de STIVE-värden som skickades.",
              cognitive: "Testområden, percentilvärden och eventuella resultattolkningar som skickades.",
            } : {
              personality_summary: "Candidate-specific summaries of personality trait results.",
              personality_scores: "Personality traits and STEN results included in the request.",
              selected_traits: "The personality traits prioritized for the role and the rationales provided to the AI.",
              personality_indicators: "Indicators and their interpretation text included in the request.",
              general_notes: "General interview notes were included.",
              question_notes: "Saved answers with their corresponding questions were included.",
              context: "The role context saved at generation was included.",
              purpose: "The purpose selected at generation.",
              motivation: "Motivation factors in the order and with the STIVE values sent to the model.",
              cognitive: "Assessment areas, percentile values and any result interpretations sent.",
            };
            const description = document.createElement("p");
            description.style.cssText = "margin:0 0 .45rem;";
            description.textContent = descriptions[group.key] || "";
            if (group.key === "purpose" && group.current_purpose_only)
              description.textContent = sv
                ? "Projektets aktuella syfte. Syftet vid genereringen finns inte sparat."
                : "The project's current purpose. The purpose at generation was not recorded.";
            content.append(description);

            const entries = [];
            const factorLabel = row => sv ? (row.sv || row.label_sv || row.en || row.label_en || row.key || "") :
              (row.en || row.label_en || row.sv || row.label_sv || row.key || "");
            for (const row of Array.isArray(group.rows) ? group.rows : []) {
              if (group.key === "selected_traits") {
                const traitLabel = sv ? (row.sv || row.en || "") : (row.en || row.sv || "");
                if (traitLabel) entries.push(traitLabel + (row.reason ? ": " + row.reason : ""));
              } else if (group.key === "personality_scores")
                entries.push((sv ? row.sv : row.en) + " · " + (row.scale || "STEN") + " " + row.value + (sv ? " av 10" : " of 10"));
              else if (group.key === "motivation") {
                const rank = Number.isInteger(row.rank) ? (sv ? " · rang " : " · rank ") + row.rank : "";
                entries.push(factorLabel(row) + " · " + (row.scale || "STIVE") + " " + row.value + (sv ? " av 5" : " of 5") + rank +
                  (row.definition ? " · " + row.definition : "") +
                  (row.score_meaning ? " · " + row.score_meaning : ""));
              } else if (group.key === "cognitive") {
                entries.push((sv ? row.label_sv : row.label_en) + " · " + (row.scale || "percentil") + " " + row.value +
                  (row.interpretation ? " · " + row.interpretation : ""));
              } else if (group.key === "personality_indicators") {
                // Older saved source snapshots may use a different trait field,
                // or have no trait label at all. Never render "undefined".
                const trait = sv
                  ? (row.trait_sv || row.trait || row.theme_sv || row.theme || "")
                  : (row.trait_en || row.trait || row.theme_en || row.theme || "");
                const indicator = row.indicator || row.label || row.name || "";
                const label = [trait, indicator].filter(value => typeof value === "string" && value.trim()).join(" · ");
                if (label) {
                  entries.push(label + (row.interpretation ? ": " + row.interpretation : ""));
                }
              }
            }
            for (const sample of Array.isArray(group.samples) ? group.samples : [])
              entries.push((sv ? sample.sv : sample.en) + (sample.excerpt ? ": " + sample.excerpt : ""));
            // Personality labels are fallback metadata. When result summaries
            // are present, listing the same traits again is redundant.
            if (group.key !== "personality_summary" || !group.samples?.length) {
              for (const label of Array.isArray(group.labels) ? group.labels : [])
                entries.push(factorLabel(label));
            }
            for (const excerpt of Array.isArray(group.excerpts) ? group.excerpts : [])
              entries.push(excerpt);
            for (const section of Array.isArray(group.sections) ? group.sections : [])
              entries.push((section.heading ? section.heading + ": " : "") + (section.text || ""));
            for (const record of Array.isArray(group.records) ? group.records : []) {
              const recordLabel = record.source ? (labels[record.source] || record.source) + " · " : "";
              entries.push(recordLabel + (record.question || "") + (record.answer ? " — " + record.answer : ""));
            }
            if (group.excerpt) entries.push(group.excerpt);
            if (group.detail) entries.push(sv ? (group.detail_sv || group.detail) : group.detail);
            if (group.has_percentile_guide)
              entries.push(sv ? "Percentilguidens generella vägledning ingick." : "The general percentile guide was included.");

            if (entries.length) {
              const rows = document.createElement("ul");
              rows.style.cssText = "margin:.35rem 0 .25rem;padding-left:1.2rem;display:grid;gap:.3rem;";
              entries.forEach(text => {
                const row = document.createElement("li");
                row.textContent = text;
                rows.append(row);
              });
              content.append(rows);
            } else {
              const unavailable = document.createElement("p");
              unavailable.style.cssText = "margin:.35rem 0 .25rem;";
              unavailable.textContent = data.sources.details_version
                ? (sv ? "Textdetaljer sparades inte för den här genereringen." : "Text details were not stored for this generation.")
                : (sv ? "Detaljer saknas för den här äldre genereringen. Underlaget återskapas inte från aktuella data." : "Details were not recorded for this earlier generation. Sources are not reconstructed from current data.");
              content.append(unavailable);
            }
            if (Number.isInteger(group.count) && entries.length < group.count) {
              const partial = document.createElement("p");
              partial.className = "text-muted small";
              partial.style.margin = ".35rem 0";
              partial.textContent = sv
                ? "Visar " + entries.length + " av " + group.count + " poster som sparats i detalj."
                : "Showing " + entries.length + " of " + group.count + " items recorded in detail.";
              content.append(partial);
            }

            const tabs = {personality_summary:"personality",personality_scores:"personality",personality_indicators:"personality",motivation:"motivation",cognitive:"cognitive",general_notes:"after-interview",question_notes:"prepare-interview"};
            let destination = null;
            const candidateMatch = endpoint.pathname.match(/\/candidates\/(\d+)\//);
            const projectHeader = document.querySelector(".process-page");
            if (group.key === "context") {
              const link = projectHeader?.querySelector('a[href*="/role-context/"]');
              if (link) destination = new URL(link.href, location.origin);
            } else if (tabs[group.key] && candidateMatch && document.querySelector(".js-open-candidate[data-candidate-id]")) {
              destination = new URL(location.href);
              destination.searchParams.delete("focus_candidate");
              destination.searchParams.set("open_candidate", candidateMatch[1]);
              destination.searchParams.set("source_tab", tabs[group.key]);
              destination.hash = group.key === "personality_summary" ? "#personality-view-descriptions" : group.key === "personality_indicators" ? "#personality-view-detailed" : "";
            }
            if (destination && destination.origin === location.origin) {
              const link = document.createElement("a");
              link.href = destination.href;
              link.target = "_blank";
              link.rel = "noopener noreferrer";
              link.className = "talena-overview-source-link";
              const linkLabel = document.createElement("span");
              linkLabel.textContent = sv ? "Öppna aktuell källa" : "Open current source";
              const linkIcon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
              linkIcon.setAttribute("viewBox", "0 0 24 24");
              linkIcon.setAttribute("fill", "none");
              linkIcon.setAttribute("stroke", "currentColor");
              linkIcon.setAttribute("stroke-width", "1.7");
              linkIcon.setAttribute("stroke-linecap", "round");
              linkIcon.setAttribute("stroke-linejoin", "round");
              linkIcon.setAttribute("aria-hidden", "true");
              linkIcon.innerHTML = '<path d="M13 5h6v6M19 5l-9 9"/><path d="M19 13v5a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5"/>';
              link.append(linkLabel, linkIcon);
              link.setAttribute("aria-label", (sv ? "Öppna aktuellt underlag i ny flik: " : "Open current source in new tab: ") + labels[group.key]);
              content.append(link);
            }
            disclosure.append(content);
            item.append(disclosure);
            list.append(item);
          }
          const note = document.createElement("div");
          note.className = "text-muted small";
          note.style.cssText = "line-height:1.6;margin-top:.65rem;";
          note.textContent = sv
            ? "Detaljerna i listan är sparade från AI-anropet för den här versionen. För äldre genereringar kan detaljer saknas och återskapas inte. Länkar öppnar aktuellt underlag, som kan ha ändrats sedan genereringen."
            : "Expanded details are saved from the AI request for this version. Details may be missing for older generations and are not reconstructed. Links open current material, which may have changed since generation.";
          const date = document.createElement("div");
          date.className = "text-muted small";
          const captured = new Date(data.sources.captured_at);
          if (!Number.isNaN(captured.getTime())) date.textContent = (sv ? "Registrerat: " : "Recorded: ") + captured.toLocaleString(sv ? "sv-SE" : "en-GB");
          if (personalityRoot) {
            const scope = document.createElement("p");
            scope.className = "text-muted small";
            scope.textContent = sv
              ? "Detta underlag gäller den gemensamma genereringen av övergripande tolkning, kombinerade drag, samspel med motivation samt potentiella styrkor och utvecklingsområden. Källorna är inte kopplade till enskilda slutsatser."
              : "These sources apply to the shared generation of the overall interpretation, combined traits, interaction with motivation, and potential strengths and development areas. Sources are not attributed to individual conclusions.";
            panel.replaceChildren(scope, heading, list, date, note);
          } else if (motivationRoot) {
            const scope = document.createElement("p");
            scope.className = "text-muted small";
            scope.textContent = sv ? "Underlaget gäller den gemensamma genereringen av motivationstolkningen och tillhörande AI-insikter." : "These sources apply to the shared generation of the motivation interpretation and related AI insights.";
            panel.replaceChildren(scope, heading, list, date, note);
          } else if (cognitiveRoot) {
            const scope = document.createElement("p");
            scope.className = "text-muted small";
            scope.textContent = sv ? "Underlaget gäller den gemensamma genereringen av den praktiska tolkningen och relevanta aspekter att beakta." : "These sources apply to the shared generation of the practical interpretation and relevant considerations.";
            panel.replaceChildren(scope, heading, list, date, note);
          } else if (isQuestion) {
            const section = document.createElement("section");
            section.className = "talena-question-basis";
            const title = document.createElement("strong");
            title.textContent = sv ? "AI:ns motivering" : "AI-generated rationale";
            section.append(title);
            const points = Array.isArray(data.basis) ? data.basis.filter(p => typeof p === "string" && p.trim()).slice(0,4) : [];
            if (points.length) {
              const bullets = document.createElement("ul");
              for (const point of points) {
                const li = document.createElement("li");
                li.textContent = point;
                bullets.append(li);
              }
              section.append(bullets);
            } else {
              const missing = document.createElement("p");
              missing.textContent = sv ? "En frågespecifik motivering saknas. Uppdatera frågan för att skapa en." : "No question-specific rationale was recorded. Regenerate the question to create one.";
              section.append(missing);
            }
            const disclaimer = document.createElement("small");
            disclaimer.textContent = sv ? "AI-genererad sammanfattning, inte en verifierad lista över källorna. Se de registrerade källorna separat." : "AI-written summary, not a verified source list. See the recorded sources separately.";
            section.append(disclaimer);
            const disclosure = document.createElement("details");
            disclosure.className = "talena-question-basis-sources";
            const summary = document.createElement("summary");
            summary.textContent = sv ? "Visa källor vid genereringen" : "View sources at generation";
            disclosure.append(summary, list);
            panel.replaceChildren(section, disclosure, date, note);
          } else {
            panel.replaceChildren(heading, list, date, note);
          }
        } catch (_error) {
          panel.textContent = sv ? "Underlaget kunde inte hämtas." : "Sources could not be loaded.";
        }
      });
    }
    const visible = hasGeneratedText(output) && (!areaRoot || areaRoot.dataset.status === "completed");
    if (control.hidden === visible) control.hidden = !visible;
    const version = output.textContent.trim();
    if (control.dataset.outputVersion !== version) {
      control.dataset.outputVersion = version;
      const dialog = host.querySelector(".talena-overview-source-dialog");
      if (dialog?.open) dialog.close();
    }
  }

  function markRule(rootSelector, headingSelector, outputSelector) {
    document.querySelectorAll(
      '[data-candidate-insights-workspace] ' + rootSelector
    ).forEach((root) => {
      const heading = root.querySelector(headingSelector);
      const output = findRuleOutput(root, outputSelector);
      const badge = setBadge(heading, hasGeneratedText(output), false);
      if (output) attachOverviewSources(root, badge, output);
    });
  }

  // #431 / #401: the Overview mirrors each area tab's own current AI text.
  // The area streams can finish after Overview was first rendered; mirror the
  // DOM source without an extra request or a second interpretation lifecycle.
  function syncOverviewMenu(card) {
    let menu = card.querySelector("[data-overview-actions]");
    if (!menu) {
      menu = document.createElement("details");
      menu.dataset.overviewActions = "";
      menu.className = "talena-overview-actions";
      const trigger = document.createElement("summary");
      trigger.setAttribute("aria-label", isSwedish() ? "Alternativ för tolkningen" : "Interpretation options");
      trigger.title = trigger.getAttribute("aria-label");
      trigger.textContent = "⋯";
      const items = document.createElement("div");
      items.className = "talena-overview-actions__items";
      menu.append(trigger, items);
      card.append(menu);
      menu.addEventListener("click", event => {
        if (event.target.closest("button, a")) {
          // Let existing handlers run before closing the disclosure.
          queueMicrotask(() => { menu.open = false; });
        }
      });
      menu.addEventListener("keydown", event => {
        if (event.key === "Escape" && menu.open) {
          event.stopPropagation();
          menu.open = false;
          trigger.focus();
        }
      });
    }
    const items = menu.querySelector(".talena-overview-actions__items");
    for (const selector of ["[data-overview-refresh]", "[data-overview-sources-control]", ".talena-overview-interpretations__cta"]) {
      const action = card.querySelector(selector);
      if (action && action.parentElement !== items) {
        action.style.cssText = "";
        action.className = "talena-overview-actions__item";
        const paths = {
          "[data-overview-refresh]": '<polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.5 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.65 4.36A9 9 0 0 0 20.5 15"/>',
          "[data-overview-sources-control]": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
          ".talena-overview-interpretations__cta": '<path d="M5 12h14m-7-7 7 7-7 7"/>',
        };
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svg.setAttribute("viewBox", "0 0 24 24");
        svg.setAttribute("fill", "none");
        svg.setAttribute("stroke", "currentColor");
        svg.setAttribute("stroke-width", "1.7");
        svg.setAttribute("stroke-linecap", "round");
        svg.setAttribute("stroke-linejoin", "round");
        svg.setAttribute("aria-hidden", "true");
        svg.classList.add("talena-overview-actions__icon");
        svg.innerHTML = paths[selector];
        const label = action.querySelector("[data-overview-refresh-label]") || document.createElement("span");
        if (!label.hasAttribute("data-overview-refresh-label")) {
          label.textContent = selector === "[data-overview-sources-control]"
            ? (isSwedish() ? "Visa underlag" : "View sources")
            : (isSwedish() ? "Gå till resultat" : "Go to results");
        }
        action.replaceChildren(svg, label);
        items.append(action);
      }
    }
    return menu;
  }

  function confirmOverviewRefresh(card, key, hasResult) {
    const sv = isSwedish();
    const area = ({personality:sv?"Personlighet":"Personality",motivation:"Motivation",cognitive:sv?"Färdighet":"Skills"})[key];
    return new Promise(resolve => {
      const dialog = document.createElement("dialog");
      dialog.className = "talena-overview-confirm";
      const form = document.createElement("form");
      form.method = "dialog";
      const icon = document.createElement("div");
      icon.className = "talena-overview-confirm__icon";
      icon.setAttribute("aria-hidden", "true");
      icon.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M20 7v5h-5M4 17v-5h5"/><path d="M5.5 8a7 7 0 0 1 11.6-2L20 12M4 12l2.9 6A7 7 0 0 0 18.5 16"/></svg>';
      const eyebrow = document.createElement("div");
      eyebrow.className = "talena-overview-confirm__eyebrow";
      eyebrow.textContent = area;
      const title = document.createElement("h2");
      title.id = "talena-overview-confirm-" + (++personalityHelpSequence);
      title.textContent = hasResult ? (sv ? "Uppdatera AI-tolkning?" : "Update AI interpretation?") : (sv ? "Generera AI-tolkning?" : "Generate AI interpretation?");
      dialog.setAttribute("aria-labelledby", title.id);
      const description = document.createElement("p");
      description.id = title.id + "-description";
      description.textContent = hasResult
        ? (sv ? "Talena skapar en ny tolkning utifrån det aktuella underlaget. Den befintliga tolkningen ersätts." : "Talena will create a new interpretation using the current evidence. The existing interpretation will be replaced.")
        : (sv ? "Talena skapar en tolkning utifrån det aktuella underlaget." : "Talena will create an interpretation using the current evidence.");
      dialog.setAttribute("aria-describedby", description.id);
      const actions = document.createElement("div");
      actions.className = "talena-overview-confirm__actions";
      const cancel = document.createElement("button");
      cancel.type = "submit";
      cancel.value = "cancel";
      cancel.autofocus = true;
      cancel.textContent = sv ? "Avbryt" : "Cancel";
      const confirm = document.createElement("button");
      confirm.type = "submit";
      confirm.value = "confirm";
      confirm.className = "talena-overview-confirm__primary";
      confirm.textContent = hasResult ? (sv ? "Uppdatera tolkning" : "Update interpretation") : (sv ? "Generera tolkning" : "Generate interpretation");
      actions.append(cancel, confirm);
      form.append(icon, eyebrow, title, description, actions);
      dialog.append(form);
      document.body.append(dialog);
      dialog.addEventListener("close", () => {
        const accepted = dialog.returnValue === "confirm";
        dialog.remove();
        card.querySelector("[data-overview-actions] > summary")?.focus({preventScroll:true});
        resolve(accepted);
      }, {once:true});
      dialog.addEventListener("click", event => {
        if (event.target !== dialog) return;
        const bounds = dialog.getBoundingClientRect();
        if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) dialog.close("cancel");
      });
      dialog.showModal();
    });
  }

  function syncOverviewRefresh(card, sourceRoot, key, content, workspace) {
    const selectors = {
      personality: "[data-personality-ai-regenerate]",
      motivation: "[data-motivation-ai-regenerate]",
      cognitive: "[data-cognitive-interpretation-regenerate]",
    };
    const source = sourceRoot?.querySelector(selectors[key]);
    let button = card.querySelector("[data-overview-refresh]");
    if (!source || !sourceRoot.dataset.regenerateUrl) {
      if (button && !button.hidden) button.hidden = true;
      return;
    }
    const sv = isSwedish();
    if (!button) {
      button = document.createElement("button");
      button.type = "button";
      button.dataset.overviewRefresh = "";
      button.className = "btn btn-sm btn-light";
      button.style.cssText = "display:inline-flex;align-items:center;gap:.45rem;margin:.5rem 0 .1rem;padding:.45rem .7rem;border:1px solid #e6dfda;border-radius:8px;background:#fff;color:var(--talena-coral-strong,#a84940);font:inherit;font-size:.78rem;font-weight:600;align-self:flex-start;";
      const icon = document.createElement("span");
      icon.setAttribute("aria-hidden", "true");
      icon.textContent = "↻";
      const label = document.createElement("span");
      label.dataset.overviewRefreshLabel = "";
      button.append(icon, label);
      card.append(button);
      button.addEventListener("click", async () => {
        const currentRoot = workspace.querySelector(sourceRoot.matches("[data-personality-ai-root]") ? "[data-personality-ai-root]" : sourceRoot.matches("[data-motivation-ai-root]") ? "[data-motivation-ai-root]" : "[data-cognitive-interpretation-root]");
        const trigger = currentRoot?.querySelector(selectors[key]);
        if (!trigger || trigger.disabled) return;
        if (!await confirmOverviewRefresh(card, key, Boolean(content?.textContent.trim()))) return;
        if (!trigger.isConnected || trigger.disabled) return;
        trigger.click();
        schedule();
      });
    }
    if (button.hidden) button.hidden = false;
    const busy = source.disabled || sourceRoot.dataset.status === "generating" || Boolean(workspace.closest("[data-admin-candidate-mirror]")?.dataset.aiInsightGenerating === "true");
    if (button.disabled !== busy) button.disabled = busy;
    const label = button.querySelector("[data-overview-refresh-label]");
    const next = busy ? (sv ? "Talena arbetar…" : "Talena is working…") : content?.textContent.trim() ? (sv ? "Uppdatera tolkning" : "Update interpretation") : (sv ? "Generera tolkning" : "Generate interpretation");
    if (label.textContent !== next) label.textContent = next;
    if (button.getAttribute("aria-busy") !== String(busy)) button.setAttribute("aria-busy", String(busy));
    let progress = card.querySelector("[data-overview-refresh-progress]");
    if (!progress) {
      progress = document.createElement("div");
      progress.dataset.overviewRefreshProgress = "";
      progress.className = "talena-overview-refresh-progress";
      progress.setAttribute("role", "status");
      const spinner = document.createElement("span");
      spinner.className = "talena-overview-refresh-spinner";
      spinner.setAttribute("aria-hidden", "true");
      progress.append(spinner, document.createTextNode(sv ? "Talena arbetar…" : "Talena is working…"));
      card.append(progress);
    }
    if (progress.hidden === busy) progress.hidden = !busy;
  }

  function syncOverviewInterpretations() {
    const definitions = [
      ["cognitive", "[data-cognitive-interpretation-root]", "[data-cognitive-ai-interpretation]"],
      ["personality", "[data-personality-ai-root]", "[data-personality-ai-interpretation]"],
      ["motivation", "[data-motivation-ai-root]", "[data-motivation-ai-interpretation]"],
    ];
    document.querySelectorAll("[data-candidate-insights-workspace]").forEach((workspace) => {
      definitions.forEach(([key, rootSelector, textSelector]) => {
        const card = workspace.querySelector('[data-overview-interpretation-card="' + key + '"]');
        if (!card) return;
        const content = card.querySelector("[data-overview-interpretation-content]");
        const empty = card.querySelector("[data-overview-interpretation-empty]");
        const message = card.querySelector("[data-overview-interpretation-empty-text]");
        const sourceRoot = workspace.querySelector(rootSelector);
        syncOverviewRefresh(card, sourceRoot, key, content, workspace);
        const sourceText = sourceRoot?.querySelector(textSelector)?.textContent.trim() || "";
        const outdated = sourceRoot?.dataset.status === "outdated";
        const current = sourceRoot?.dataset.hasResult === "true" &&
          !["outdated", "generating"].includes(sourceRoot?.dataset.status);
        const value = current ? sourceText : "";
        if (content && content.textContent !== value) content.textContent = value;
        if (content && content.classList.contains("d-none") !== !value) content.classList.toggle("d-none", !value);
        if (empty && empty.classList.contains("d-none") !== Boolean(value)) empty.classList.toggle("d-none", Boolean(value));
        if (message) {
          const sv = isSwedish();
          const newMessage = outdated
            ? (sv ? "Tolkningen behöver uppdateras innan den kan visas här." : "Update the interpretation before viewing it here.")
            : (sv ? "Ingen tolkning har skapats för detta område ännu." : "No interpretation has been generated for this area yet.");
          if (message.textContent.trim() !== newMessage) message.textContent = newMessage;
        }
      });
    });
  }

  function markRichTextHeadings() {
    // #442: one discreet AI tag per *generated report section*. Do not
    // label every generated Markdown subheading as a separate AI result.
    document.querySelectorAll(
      '[data-candidate-insights-workspace] .after-interview-tab-card'
    ).forEach((card) => {
      const body = card.querySelector(
        '[data-after-interview-block-content][data-after-interview-ai-origin="true"]'
      );
      const heading = card.querySelector(
        ".after-interview-tab-card__header .after-interview-tab-card__title"
      );
      if (!heading) return;
      setBadge(heading, hasGeneratedText(body), false);
    });
  }

  function markManagerReportBlocks() {
    // Only indicate genuinely AI-originated content at the section level.
    // Skills and Motivation are static Sova results/reference guidance here,
    // so never mislabel them as AI-generated.
    document.querySelectorAll(
      "[data-candidate-insights-workspace] .after-interview-manager-report"
    ).forEach((report) => {
      const personality = report.querySelector(
        ".after-interview-manager-report__personality"
      );
      const wellbeing = report.querySelector(
        ".after-interview-manager-report__wellbeing"
      );
      const sources = [personality, wellbeing].filter(Boolean);
      const fields = sources.flatMap((section) => [
        ...section.querySelectorAll(
          "[data-manager-report-edit-key][data-manager-report-ai-text]"
        ),
      ]);
      const hasAi = fields.some((field) =>
        (field.dataset.managerReportAiText || "").trim()
      );
      const hasManualEdit = fields.some((field) =>
        field.dataset.managerReportManuallyEdited === "true"
      );
      const badge = setBadge(
        personality?.querySelector(
          ".after-interview-manager-report__personality-title"
        ),
        hasAi,
        hasManualEdit,
      );
      attachPersonalityHelp(badge, hasManualEdit);
      // Historical layouts may still have a badge next to Tips for trivsel.
      // Keep a single badge for the whole AI-generated personality guidance.
      setBadge(
        wellbeing?.querySelector(
          ".after-interview-manager-report__wellbeing-title"
        ),
        false,
        false,
      );
      fields.forEach((field) => {
        const previous = field.previousElementSibling;
        if (previous?.classList.contains("talena-ai-field-badge")) {
          previous.remove();
        }
      });
    });
  }

  let scheduled = false;
  function syncPersonalityActions(root) {
    const isQuestions = root.matches("[data-combined-questions-root]");
    const isOverall = root.matches("[data-overall-picture-structured-card]");
    const refreshSelector = isOverall ? "[data-overall-picture-generate]" : isQuestions ? "[data-pre-interview-questions-regenerate]" : root.matches("[data-cognitive-interpretation-root]") ? "[data-cognitive-interpretation-regenerate]" : root.matches("[data-motivation-ai-root]") ? "[data-motivation-ai-regenerate]" : "[data-personality-ai-regenerate]";
    const refresh = root.querySelector(refreshSelector);
    const headerActions = isOverall ? root.querySelector(".after-interview-tab-card__header") : isQuestions ? root.querySelector(".pre-interview-question-actions") : null;
    if (!refresh && (!headerActions || !headerActions.querySelector("[data-candidate-pdf-toolbar] button"))) return;
    let menu = root.querySelector("[data-personality-actions]");
    if (!menu) {
      menu = document.createElement("details");
      menu.dataset.personalityActions = "";
      menu.dataset.overviewActions = "";
      menu.className = "talena-overview-actions talena-personality-actions";
      const summary = document.createElement("summary");
      summary.textContent = "⋯";
      summary.setAttribute("aria-label", isQuestions ? (isSwedish() ? "Alternativ för intervjufrågor" : "Interview question options") : (isSwedish() ? "Alternativ för tolkningen" : "Interpretation options"));
      const items = document.createElement("div");
      items.className = "talena-overview-actions__items";
      menu.append(summary, items);
      // Leave native controls and PDF toolbar in place for their lifecycle.
      const pair = refresh?.closest(".talena-candidate-report-button-pair");
      if (headerActions) headerActions.append(menu);
      else (pair || refresh).after(menu);
      menu.addEventListener("keydown", event => {
        if (event.key === "Escape" && menu.open) {
          event.stopPropagation();
          menu.open = false;
          summary.focus();
        }
      });
    }
    const items = menu.querySelector(".talena-overview-actions__items");
    const sv = isSwedish();
    // Keep the intended ordering even if the PDF toolbar or sources mount later.
    const actions = [
      ["refresh", refreshSelector, isOverall ? (sv ? "Generera / uppdatera Helhetsbild" : "Generate / update Overall picture") : isQuestions ? (sv ? "Uppdatera alla frågor" : "Regenerate all questions") : (sv ? "Uppdatera tolkning" : "Update interpretation"), '<path d="M20 7v5h-5M4 17v-5h5M5.5 8a7 7 0 0 1 11.6-2L20 12M4 12l2.9 6A7 7 0 0 0 18.5 16"/>'],
      ["sources", isOverall ? "[data-overall-picture-sources]" : "[data-overview-sources-control]", sv ? "Visa underlag" : "View sources", '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>'],
      ["pdf", isQuestions ? '[data-candidate-pdf-toolbar] [data-download-format="pdf"]' : "[data-candidate-pdf-toolbar] button", sv ? "Ladda ner PDF" : "Download PDF", '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M12 12v6m-3-3 3 3 3-3"/>'],
      ["word", '[data-candidate-pdf-toolbar] [data-download-format="word"]', sv ? "Ladda ner som Word" : "Download as Word", '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 13h8M8 17h8"/>'],
    ];
    for (const [key, selector, label, iconPath] of actions) {
      if ((isQuestions && key === "sources") || (!isQuestions && key === "word")) continue;
      const native = (headerActions || root).querySelector(selector);
      let action = items.querySelector('[data-personality-action="' + key + '"]');
      if (!native) {
        if (action && !action.hidden) action.hidden = true;
        continue;
      }
      if (!action) {
        action = document.createElement("button");
        action.type = "button";
        action.dataset.personalityAction = key;
        action.className = "talena-overview-actions__item";
        const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        icon.setAttribute("viewBox", "0 0 24 24");
        icon.setAttribute("fill", "none");
        icon.setAttribute("stroke", "currentColor");
        icon.setAttribute("stroke-width", "1.7");
        icon.setAttribute("stroke-linecap", "round");
        icon.setAttribute("stroke-linejoin", "round");
        icon.setAttribute("aria-hidden", "true");
        icon.classList.add("talena-overview-actions__icon");
        icon.innerHTML = iconPath;
        action.append(icon, document.createTextNode(label));
        items.append(action);
        action.addEventListener("click", () => {
          const target = (headerActions || root).querySelector(selector);
          if (!target || target.disabled || target.hidden || target.classList.contains("d-none")) return;
          menu.open = false;
          menu.querySelector("summary").focus({preventScroll:true});
          target.click();
        });
      }
      const hidden = native.hidden || native.classList.contains("d-none");
      if (action.hidden !== hidden) action.hidden = hidden;
      if (action.disabled !== native.disabled) action.disabled = native.disabled;
      if (!native.classList.contains("talena-personality-native-action")) native.classList.add("talena-personality-native-action");
    }
    // CSS order keeps the menu last without moving DOM nodes on every observer pass.
    const ordered = ["refresh", "sources", "pdf", "word"].map(key => items.querySelector('[data-personality-action="' + key + '"]')).filter(Boolean);
    if (ordered.some((action, index) => items.children[index] !== action)) {
      ordered.forEach(action => items.append(action));
    }
  }

  function syncQuestionActions(card) {
    const heading = card.querySelector(".personality-question-card__heading");
    const sources = card.querySelector("[data-overview-sources-control]");
    const refresh = card.querySelector("[data-pre-interview-single-regenerate]");
    if (!heading || !sources) return;
    let menu = heading.querySelector("[data-question-actions]");
    if (!menu) {
      menu = document.createElement("details");
      menu.dataset.questionActions = "";
      menu.dataset.overviewActions = "";
      menu.className = "talena-overview-actions talena-question-actions";
      const trigger = document.createElement("summary");
      trigger.textContent = "⋯";
      trigger.setAttribute("aria-label", isSwedish() ? "Alternativ för frågan" : "Question options");
      const items = document.createElement("div");
      items.className = "talena-overview-actions__items";
      menu.append(trigger, items);
      heading.append(menu);
      menu.addEventListener("keydown", event => {
        if (event.key === "Escape" && menu.open) {
          event.stopPropagation();
          menu.open = false;
          trigger.focus();
        }
      });
    }
    const items = menu.querySelector(".talena-overview-actions__items");
    for (const [key, native, label, path] of [
      ["refresh", refresh, isSwedish() ? "Uppdatera fråga" : "Regenerate question", '<path d="M20 7v5h-5M4 17v-5h5M5.5 8a7 7 0 0 1 11.6-2L20 12M4 12l2.9 6A7 7 0 0 0 18.5 16"/>'],
      ["sources", sources, isSwedish() ? "Visa underlag" : "View sources", '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>']
    ]) {
      let action = items.querySelector('[data-question-action="' + key + '"]');
      if (!native) {
        if (action) action.remove();
        continue;
      }
      if (!action) {
        action = document.createElement("button");
        action.type = "button";
        action.dataset.questionAction = key;
        action.className = "talena-overview-actions__item";
        const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        for (const [attr, value] of Object.entries({viewBox:"0 0 24 24", fill:"none", stroke:"currentColor", "stroke-width":"1.7", "stroke-linecap":"round", "stroke-linejoin":"round", "aria-hidden":"true"})) icon.setAttribute(attr, value);
        icon.classList.add("talena-overview-actions__icon");
        icon.innerHTML = path;
        action.append(icon, document.createTextNode(label));
        items.append(action);
        action.addEventListener("click", () => {
          const target = card.querySelector(key === "refresh" ? "[data-pre-interview-single-regenerate]" : "[data-overview-sources-control]");
          if (!target || target.disabled || target.hidden || target.classList.contains("d-none")) return;
          menu.open = false;
          menu.querySelector("summary").focus({preventScroll:true});
          target.click();
        });
      }
      const hidden = native.hidden || native.classList.contains("d-none");
      if (action.hidden !== hidden) action.hidden = hidden;
      if (action.disabled !== native.disabled) action.disabled = native.disabled;
      if (!native.classList.contains("talena-question-native-action")) native.classList.add("talena-question-native-action");
    }
  }

  function syncInterviewAreaTabs(root) {
    const tabs = [...root.querySelectorAll("[data-interview-area-tab]")];
    const sections = [...root.querySelectorAll("[data-interview-question-source]")];
    if (!tabs.length || !sections.length) return;
    const workspace = root.closest("[data-candidate-insights-workspace]");
    const candidateKey = root.dataset.refreshUrl || "";
    const remembered = workspace?.dataset.interviewAreaCandidate === candidateKey
      ? workspace.dataset.interviewActiveArea : "";
    const active = tabs.some(tab => tab.dataset.interviewAreaTab === remembered)
      ? remembered : tabs[0].dataset.interviewAreaTab;
    function select(key) {
      if (workspace) {
        workspace.dataset.interviewAreaCandidate = candidateKey;
        workspace.dataset.interviewActiveArea = key;
      }
      tabs.forEach(tab => {
        const pressed = String(tab.dataset.interviewAreaTab === key);
        if (tab.getAttribute("aria-pressed") !== pressed) tab.setAttribute("aria-pressed", pressed);
        if (tab.classList.contains("is-active") !== (pressed === "true")) tab.classList.toggle("is-active", pressed === "true");
      });
      sections.forEach(section => {
        const inactive = section.dataset.interviewQuestionSource !== key;
        if (section.classList.contains("interview-area-inactive") !== inactive)
          section.classList.toggle("interview-area-inactive", inactive);
      });
    }
    tabs.forEach(tab => {
      if (tab.dataset.interviewTabBound) return;
      tab.dataset.interviewTabBound = "true";
      tab.addEventListener("click", () => { select(tab.dataset.interviewAreaTab); schedule(); });
    });
    select(active);
  }

  function scan() {
    if (!document.querySelector("[data-candidate-insights-workspace]")) return;
    document.querySelectorAll("[data-candidate-insights-workspace]").forEach(removeLegacyKickers);
    syncOverviewInterpretations();
    RULES.forEach((rule) => markRule(...rule));
    document.querySelectorAll("[data-candidate-insights-workspace] [data-overview-interpretation-card]").forEach(syncOverviewMenu);
    document.querySelectorAll("[data-candidate-insights-workspace] :is([data-personality-ai-root], [data-motivation-ai-root], [data-cognitive-interpretation-root], [data-combined-questions-root])").forEach(syncPersonalityActions);
    document.querySelectorAll("[data-combined-questions-root]").forEach(syncInterviewAreaTabs);
    document.querySelectorAll("[data-combined-questions-root] [data-interview-question-source]:not(.interview-area-inactive) [data-interview-source-area]").forEach(card => {
      const output = card.querySelector(".personality-question-card__text");
      if (output) { attachOverviewSources(card, true, output); syncQuestionActions(card); }
    });
    document.querySelectorAll("[data-overall-picture-structured-card]").forEach(syncPersonalityActions);
    markRichTextHeadings();
    markManagerReportBlocks();
  }

  function schedule() {
    if (scheduled) return;
    scheduled = true;
    window.requestAnimationFrame(() => {
      scheduled = false;
      scan();
    });
  }

  function start() {
    const styles = document.createElement("style");
    styles.textContent = `
      [data-overall-picture-structured-card] .talena-personality-native-action { display:none!important; }
      [data-overall-picture-structured-card]:has([data-personality-actions] [data-personality-action="refresh"]) [data-overall-picture-generate]:not([aria-busy="true"]),
      [data-overall-picture-structured-card]:has([data-personality-actions] [data-personality-action="pdf"]) [data-candidate-pdf-toolbar] { display:none!important; }
      [data-overall-picture-structured-card] .talena-candidate-report-button-pair:has([data-overall-picture-generate]:not([aria-busy="true"])):has(.talena-personality-native-action) { gap:0!important; }

      [data-overall-picture-structured-card] .after-interview-tab-card__header > [data-personality-actions] { position:relative; top:auto; right:auto; flex:0 0 auto; margin-left:auto; }
      [data-overall-picture-structured-card] .talena-personality-actions > summary { width:42px;height:42px;border-radius:12px; }
      [data-overall-picture-structured-card] .talena-overview-actions__items { top:48px; }
      [data-overall-picture-structured-card] .talena-overview-actions__item { display:flex;align-items:center;gap:10px;width:100%;min-height:36px;border:0;background:#fff;color:#423936;text-align:left;font:inherit;font-size:.78rem;padding:8px 10px;border-radius:6px;cursor:pointer; }
      [data-overall-picture-structured-card] .talena-overview-actions__item:hover:not(:disabled) { background:#fff2ef;color:#a84940; }
      [data-overall-picture-structured-card] .talena-overview-actions__item[hidden] {display:none!important;}
      [data-overall-picture-structured-card] .after-interview-tab-card__header > .talena-candidate-report-button-pair:has([data-overall-picture-generate]:not([aria-busy="true"])) {gap:0;}
      [data-overall-picture-structured-card] [data-overall-picture-generate][aria-busy="true"] {display:inline-flex!important;}

      [data-combined-questions-root] .pre-interview-question-actions > [data-personality-actions] { order:99; }

      [data-interview-source-area] .talena-question-native-action { display:none!important; }
      [data-interview-source-area] .personality-question-card__heading { position:relative; padding-right:40px; }
      [data-interview-source-area] .talena-question-actions { top:0; right:0; }
      [data-interview-source-area]:has(.talena-question-actions[open]) { overflow:visible!important; position:relative; z-index:21; }
      [data-interview-source-area] .talena-question-actions .talena-overview-actions__items > button { display:flex; align-items:center; gap:10px; width:100%; min-height:36px; border:0; background:#fff; color:#423936; text-align:left; font:inherit; font-size:.78rem; padding:8px 10px; border-radius:6px; cursor:pointer; }
      [data-interview-source-area] .talena-question-actions .talena-overview-actions__items > button:hover:not(:disabled) { background:#fff2ef; color:#a84940; }
      [data-interview-source-area] .talena-question-actions .talena-overview-actions__items > button[hidden] { display:none!important; }
      .talena-question-basis { padding:14px; background:#faf9f7; border:1px solid #e6dfda; border-radius:12px; margin-bottom:14px; }
      .talena-question-basis ul { padding-left:1.15rem; margin:.65rem 0; display:grid; gap:.45rem; }
      .talena-question-basis p { margin:.65rem 0; }
      .talena-question-basis small { color:#756e69; font-size:.72rem; }
      .talena-question-basis-sources { margin:0 0 14px; }
      .talena-question-basis-sources > summary { cursor:pointer; color:#a84940; font-weight:600; margin-bottom:8px; }

      .process-page [data-combined-questions-root] .pre-interview-question-actions:has([data-personality-actions]) button[data-pre-interview-questions-regenerate],
      .process-page [data-combined-questions-root] .pre-interview-question-actions:has([data-personality-actions]) [data-candidate-pdf-toolbar] > button.talena-candidate-pdf-button { display:none!important; }

      [data-combined-questions-root] .pre-interview-question-actions:has([data-personality-actions]) [data-pre-interview-questions-regenerate],
      [data-combined-questions-root] .pre-interview-question-actions:has([data-personality-actions]) [data-candidate-pdf-toolbar] > button,
      [data-combined-questions-root] .pre-interview-question-actions:has([data-personality-actions]) [data-pre-interview-questions-regenerate],
      [data-combined-questions-root] .pre-interview-question-actions:has([data-personality-actions]) [data-candidate-pdf-toolbar] > button,
      [data-combined-questions-root] .pre-interview-question-actions .talena-personality-native-action,
      [data-personality-ai-root] .talena-personality-native-action,
      [data-motivation-ai-root] .talena-personality-native-action,
      [data-cognitive-interpretation-root] .talena-personality-native-action,
      [data-cognitive-interpretation-root]:has([data-personality-actions]) [data-cognitive-interpretation-regenerate],
      [data-cognitive-interpretation-root]:has([data-personality-actions]) [data-candidate-pdf-toolbar] > button,
      [data-motivation-ai-root]:has([data-personality-actions]) [data-motivation-ai-regenerate],
      [data-motivation-ai-root]:has([data-personality-actions]) [data-candidate-pdf-toolbar] > button { display:none!important; }
      :is([data-personality-ai-root], [data-motivation-ai-root], [data-cognitive-interpretation-root], [data-combined-questions-root]) .talena-personality-actions { position:relative; top:auto; right:auto; flex:0 0 auto; align-self:center; }
      :is([data-personality-ai-root], [data-motivation-ai-root], [data-cognitive-interpretation-root], [data-combined-questions-root]) .talena-personality-actions > summary { width:42px; height:42px; border-radius:12px; }
      :is([data-personality-ai-root], [data-motivation-ai-root], [data-cognitive-interpretation-root], [data-combined-questions-root]) .talena-personality-actions .talena-overview-actions__items { top:48px; }
      :is([data-personality-ai-root], [data-motivation-ai-root], [data-cognitive-interpretation-root], [data-combined-questions-root]) .talena-personality-actions > summary:hover { background:#fff2ef; color:#a84940; }

      :is([data-personality-ai-root], [data-motivation-ai-root], [data-cognitive-interpretation-root]) .talena-personality-source-control { margin:0!important; align-self:center!important; min-height:36px; white-space:nowrap; }
      :is([data-personality-ai-root], [data-motivation-ai-root], [data-cognitive-interpretation-root]) .talena-personality-source-control[hidden] { display:none!important; }
      :is([data-personality-ai-root], [data-motivation-ai-root], [data-cognitive-interpretation-root]) .talena-personality-source-control:hover { background:#fff2ef!important; border-color:#e7bab3!important; }

      .talena-overview-confirm { width:min(440px,calc(100vw - 32px)); max-height:85dvh; overflow:auto; border:1px solid #e6dfda; border-radius:18px; padding:26px; background:#fff; color:#25211f; font-family:inherit; box-shadow:0 24px 80px #29201c33; }
      .talena-overview-confirm::backdrop { background:rgba(35,29,26,.42); }
      .talena-overview-confirm__icon { display:grid; place-items:center; width:44px; height:44px; border-radius:12px; background:#faeae5; color:#a84940; margin-bottom:16px; }
      .talena-overview-confirm__icon svg { width:22px; height:22px; }
      .talena-overview-confirm__eyebrow { font-size:.7rem; font-weight:700; color:#a84940; text-transform:uppercase; letter-spacing:.08em; margin-bottom:5px; }
      .talena-overview-confirm h2 { font-size:1.25rem; font-weight:700; margin:0 0 10px; }
      .talena-overview-confirm p { color:#756e69; font-size:.85rem; line-height:1.65; margin:0; }
      .talena-overview-confirm__actions { display:flex; flex-wrap:wrap; justify-content:flex-end; gap:9px; margin-top:24px; }
      .talena-overview-confirm__actions button { border:1px solid #e6dfda; border-radius:9px; background:#fff; color:#423936; padding:10px 15px; font:inherit; font-size:.8rem; font-weight:600; cursor:pointer; }
      .talena-overview-confirm__actions button:hover { background:#faf5f2; }
      .talena-overview-confirm__actions .talena-overview-confirm__primary { background:#a84940; color:#fff; border-color:#a84940; }
      .talena-overview-confirm__actions .talena-overview-confirm__primary:hover { background:#903e36; }
      .talena-overview-confirm__actions button:focus-visible { outline:2px solid #a84940; outline-offset:3px; }

      .talena-overview-source-dialog .talena-overview-source-link { display:inline-flex; align-items:center; justify-content:center; gap:7px; margin-top:9px; padding:6px 10px; min-height:30px; border:1px solid #e6dfda; border-radius:7px; background:#fff; color:#a84940; font-size:.75rem; font-weight:600; line-height:1.35; text-decoration:none; transition:background-color .15s,border-color .15s,color .15s; }
      .talena-overview-source-dialog .talena-overview-source-link svg { width:13px; height:13px; flex:0 0 13px; }
      .talena-overview-source-dialog .talena-overview-source-link:hover { background:#fff2ef; border-color:#e7bab3; color:#934239; text-decoration:none; }
      .talena-overview-source-dialog .talena-overview-source-link:focus-visible { outline:2px solid #a84940; outline-offset:2px; }
      @media (prefers-reduced-motion:reduce) { .talena-overview-source-dialog .talena-overview-source-link { transition:none; } }

      [data-overview-interpretation-card] { position:relative; }
      [data-overview-interpretation-card] .talena-ai-title-row { padding-right:34px; flex-wrap:wrap; }
      .talena-overview-actions { position:absolute; top:12px; right:12px; z-index:2; }
      .talena-overview-actions[open] { z-index:20; }
      .talena-overview-actions > summary { list-style:none; display:grid; place-items:center; width:30px; height:30px; border:1px solid #e6dfda; border-radius:8px; background:#fff; color:#615b56; cursor:pointer; font-size:22px; line-height:1; }
      .talena-overview-actions > summary::-webkit-details-marker { display:none; }
      .talena-overview-actions__items { position:absolute; right:0; top:36px; width:214px; max-width:calc(100vw - 48px); padding:5px; background:#fff; border:1px solid #e6dfda; border-radius:11px; box-shadow:0 6px 22px #29201c16; }
      :is([data-overview-interpretation-card], [data-personality-ai-root], [data-motivation-ai-root], [data-cognitive-interpretation-root], [data-combined-questions-root]) .talena-overview-actions__items > .talena-overview-actions__item { display:flex; align-items:center; justify-content:flex-start; gap:10px; width:100%; min-height:36px; box-sizing:border-box; text-align:left; padding:8px 10px; margin:0; border:0; background:transparent; color:#423936; font:inherit; font-size:.78rem; font-weight:500; line-height:1.35; text-decoration:none; border-radius:6px; cursor:pointer; box-shadow:none; }
      .talena-overview-actions__icon { width:16px; height:16px; flex:0 0 16px; color:#a84940; }
      :is([data-overview-interpretation-card], [data-personality-ai-root], [data-motivation-ai-root], [data-cognitive-interpretation-root], [data-combined-questions-root]) .talena-overview-actions__items > .talena-overview-actions__item:hover:not(:disabled) { background:#fff2ef; color:#a84940; }
      .talena-overview-actions__item:focus-visible, .talena-overview-actions > summary:focus-visible { outline:2px solid #a84940; outline-offset:1px; }
      .talena-overview-actions__items .talena-overview-actions__item:disabled { opacity:.5; cursor:wait; }
      .talena-overview-actions__items [hidden], .talena-overview-refresh-progress[hidden] { display:none!important; }
      .talena-overview-refresh-progress { display:flex; align-items:center; gap:9px; margin-top:14px; padding:10px 12px; border:1px solid #f1d3ce; border-radius:9px; background:#fff5f3; color:#a84940; font-size:.78rem; font-weight:600; }
      .talena-overview-refresh-spinner { width:16px; height:16px; flex:0 0 16px; border:2px solid #edc5bf; border-top-color:#a84940; border-radius:50%; animation:talena-overview-spin .8s linear infinite; }
      @keyframes talena-overview-spin { to { transform:rotate(360deg); } }
      @media (prefers-reduced-motion:reduce) { .talena-overview-refresh-spinner { animation:none; } }
    `;
    document.head.append(styles);
    document.addEventListener("click", event => {
      document.querySelectorAll("[data-overview-actions][open]").forEach(menu => {
        if (!menu.contains(event.target)) menu.open = false;
      });
    });
    scan();
    const observer = new MutationObserver((changes) => {
      if (changes.some((change) =>
        change.type === "characterData" ||
        change.type === "childList" ||
        (change.type === "attributes" &&
          ["class", "hidden", "data-has-result", "data-status", "data-manager-report-ai-text", "disabled"].includes(change.attributeName))
      )) {
        schedule();
      }
    });
    observer.observe(document.body, {
      subtree: true, childList: true, characterData: true,
      attributes: true, attributeFilter: ["class", "hidden", "data-has-result", "data-status", "data-manager-report-ai-text", "disabled"]
    });
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start, { once: true });
  } else start();
})();
