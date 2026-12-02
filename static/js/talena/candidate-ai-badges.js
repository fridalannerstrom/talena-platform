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
    row?.classList.add("talena-ai-title-row--personality-help");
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
    if (!card.matches("[data-overview-interpretation-card]") || !badge) return;
    let control = card.querySelector("[data-overview-sources-control]");
    if (!control) {
      control = document.createElement("button");
      control.type = "button";
      control.dataset.overviewSourcesControl = "";
      control.style.cssText = "display:inline-flex;align-items:center;gap:.45rem;align-self:flex-start;margin:.75rem 0;padding:.45rem .7rem;border:1px solid #e6dfda;border-radius:8px;background:#fff;color:var(--talena-coral-strong,#a84940);font:inherit;font-size:.78rem;font-weight:600;cursor:pointer;";
      control.textContent = isSwedish() ? "ⓘ  Visa underlag" : "ⓘ  View sources";
      control.setAttribute("aria-haspopup", "dialog");
      output.after(control);

      const dialog = document.createElement("dialog");
      dialog.className = "talena-question-refresh-dialog talena-overview-source-dialog";
      dialog.style.cssText = "width:min(540px,calc(100vw - 32px));max-height:85dvh;overflow:auto;padding:0;border:1px solid #e6dfda;border-radius:18px;background:#fff;color:#25211f;box-shadow:0 24px 80px #29201c33;";
      const header = document.createElement("div");
      header.style.cssText = "display:flex;align-items:flex-start;justify-content:space-between;gap:1rem;padding:1.5rem 1.5rem 1.1rem;border-bottom:1px solid #eee9e5;";
      const titles = document.createElement("div");
      const kicker = document.createElement("div");
      kicker.style.cssText = "color:#a84940;font-size:.68rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;margin-bottom:.35rem;";
      kicker.textContent = isSwedish() ? "AI-transparens" : "AI transparency";
      const title = document.createElement("h2");
      title.style.cssText = "font-size:1.25rem;font-weight:700;margin:0;";
      title.textContent = isSwedish() ? "Underlag för AI-insikten" : "Sources for the AI insight";
      title.id = "talena-overview-sources-" + (++personalityHelpSequence);
      dialog.setAttribute("aria-labelledby", title.id);
      const subtitle = document.createElement("div");
      subtitle.style.cssText = "font-size:.8rem;color:#756e69;margin-top:.35rem;";
      subtitle.textContent = card.querySelector("[data-overview-interpretation-title]")?.textContent.trim() || "";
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
      card.append(dialog);
      dialog.addEventListener("close", () => { if (control.isConnected) (card.querySelector("[data-overview-actions] > summary") || control).focus({preventScroll:true}); });
      dialog.addEventListener("click", event => {
        if (event.target !== dialog) return;
        const bounds = dialog.getBoundingClientRect();
        if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) dialog.close();
      });
      control.addEventListener("click", async () => {
        if (dialog.open) return;
        dialog.showModal();
        const sv = isSwedish();
        const unavailable = sv
          ? "Underlag för denna generering är inte fullständigt registrerat. Uppdatera tolkningen för att registrera nytt underlag."
          : "Sources for this generation were not fully recorded. Regenerate the interpretation to record new sources.";
        const workspace = card.closest("[data-candidate-insights-workspace]");
        const root = workspace?.querySelector("[data-combined-questions-root]");
        const url = root?.dataset.refreshUrl;
        if (!url) { panel.textContent = unavailable; return; }
        panel.textContent = sv ? "Hämtar underlag…" : "Loading sources…";
        try {
          const endpoint = new URL(url, window.location.origin);
          endpoint.searchParams.set("overview_sources", card.dataset.overviewInterpretationCard);
          const response = await fetch(endpoint, {credentials: "same-origin", headers: {"X-Requested-With": "XMLHttpRequest"}});
          if (!response.ok) throw new Error("Sources unavailable");
          const data = await response.json();
          if (!data.available || !data.sources?.groups?.length ||
              data.interpretation?.trim() !== output.textContent.trim()) {
            panel.textContent = unavailable;
            return;
          }
          const labels = sv ? {
            personality_summary: "Personlighet: kandidatspecifik resultatsammanfattning",
            personality_scores: "Personlighet: testresultat",
            personality_indicators: "Personlighetsindikatorer",
            general_notes: "Allmänna intervjuanteckningar",
            question_notes: "Sparade intervjusvar och anteckningar",
            motivation: "Motivationsfaktorer (STIVE, 1–5)",
            cognitive: "Färdighetsresultat (percentiler)",
            context: "Projektets rollkontext",
            purpose: "Projektets syfte",
            verbal: "Verbalt", logical: "Logiskt", numerical: "Numeriskt",
          } : {
            personality_summary: "Personality: candidate-specific result summary",
            personality_scores: "Personality: assessment results",
            personality_indicators: "Personality indicators",
            general_notes: "General interview notes",
            question_notes: "Saved interview answers and notes",
            motivation: "Motivation factors (STIVE, 1–5)",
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
            item.style.cssText = "display:flex;align-items:flex-start;gap:.7rem;padding:.75rem;border:1px solid #ebe5e0;border-radius:10px;background:#faf9f7;";
            const icon = document.createElement("span");
            icon.setAttribute("aria-hidden", "true");
            icon.style.cssText = "display:grid;place-items:center;flex:0 0 30px;height:30px;border-radius:8px;background:#f8eae6;color:#a84940;font-size:1rem;";
            icon.textContent = ({context:"▤",purpose:"◎",general_notes:"☷",question_notes:"☷",cognitive:"▥",motivation:"✦",personality_summary:"◈",personality_scores:"◈",personality_indicators:"◈"})[group.key] || "•";
            const body = document.createElement("div");
            body.style.cssText = "flex:1;min-width:0;font-weight:600;padding-top:.25rem;";
            body.textContent = labels[group.key];
            item.append(icon, body);
            if (Number.isInteger(group.count)) {
              const count = document.createElement("span");
              count.style.cssText = "border-radius:999px;background:#f3e5e0;color:#934d42;padding:.2rem .55rem;font-size:.72rem;font-weight:600;";
              count.textContent = String(group.count);
              item.append(count);
            }
            const description = document.createElement("div");
            description.style.cssText = "font-weight:400;font-size:.76rem;color:#756e69;line-height:1.55;margin-top:.25rem;";
            const descriptions = sv ? {
              personality_summary: "Resultatsammanfattningar per drag, inte råa STEN-värden.",
              personality_indicators: "Tolkningar av indikatorresultat från testet.",
              general_notes: "Det allmänna intervjuunderlaget ingick.",
              question_notes: "Sparade svar med tillhörande intervjufrågor ingick.",
              context: "Rollkontexten som var sparad vid genereringen ingick.",
              purpose: "Syftet som var valt vid genereringen.",
              motivation: "Faktorernas värden på den femgradiga STIVE-skalan.",
              cognitive: "De percentilvärden som ingick i anropet.",
            } : {
              personality_summary: "Result summaries per trait, not raw STEN scores.",
              personality_indicators: "Interpretations of assessment indicator results.",
              general_notes: "General interview notes were included.",
              question_notes: "Saved answers and their corresponding questions were included.",
              context: "The role context saved at generation was included.",
              purpose: "The purpose selected at generation.",
              motivation: "Factor values on the five-point STIVE scale.",
              cognitive: "Percentile values included in the request.",
            };
            description.textContent = descriptions[group.key] || "";
            if (description.textContent) body.append(description);
            const appendExcerpt = (parent, excerpt, label) => {
              if (typeof excerpt !== "string" || !excerpt.trim()) return;
              const quote = document.createElement("div");
              quote.style.cssText = "font-weight:400;font-size:.78rem;line-height:1.55;color:#615b56;background:#fff;border-left:2px solid #d6a49b;border-radius:0 6px 6px 0;padding:.5rem .65rem;margin-top:.5rem;overflow-wrap:anywhere;";
              if (label) {
                const heading = document.createElement("strong");
                heading.style.cssText = "display:block;font-size:.74rem;margin-bottom:.2rem;color:#352d29;";
                heading.textContent = label;
                quote.append(heading);
              }
              const value = document.createElement("span");
              value.textContent = excerpt;
              quote.append(value);
              parent.append(quote);
            };
            const excerptContent = document.createElement("div");
            const excerptLabel = sv ? "Utdrag ur AI-underlaget" : "Excerpt from AI input";
            if (group.key === "general_notes") {
              // Older snapshots stored flattened Markdown. Format only the
              // text actually retained, without reconstructing missing data.
              let sections = group.sections;
              if (!Array.isArray(sections) && group.excerpt) {
                sections = group.excerpt.split(/\s*#{1,6}\s+/).filter(Boolean).map((text, index) => {
                  const match = text.match(/^(Intervjuunderlag:\s*(?:Personlighet|Motivation|Färdighet)|Interview (?:notes|evidence):\s*(?:Personality|Motivation|Skills|Cognitive))\s*(.*)$/i);
                  return match ? {heading: match[1], text: match[2]} : {heading: "", text};
                });
              }
              for (const section of (sections || []).slice(0,4)) {
                appendExcerpt(excerptContent, section.text, section.heading || excerptLabel);
              }
            } else if (group.key === "question_notes") {
              const records = Array.isArray(group.records) ? group.records : [];
              if (records.length) {
                for (const record of records.slice(0,2)) {
                  const source = ({personality:sv?"Personlighet":"Personality",motivation:"Motivation",cognitive:sv?"Färdighet":"Skills"})[record.source];
                  appendExcerpt(excerptContent, record.question, (sv ? "Intervjufråga" : "Interview question") + (source ? " · " + source : ""));
                  appendExcerpt(excerptContent, record.answer, sv ? "Sparat svar / anteckning" : "Saved answer / note");
                }
              } else if (group.excerpt) {
                // A legacy excerpt can end in the middle of a JSON string.
                // Do not display technical syntax or guess the missing answer.
                appendExcerpt(excerptContent, sv ? "Uppdatera tolkningen för att visa frågan och svaret i läsbart format." : "Regenerate the interpretation to display the question and answer in a readable format.", excerptLabel);
              }
            } else if (group.excerpt) {
              appendExcerpt(excerptContent, group.excerpt, excerptLabel);
            }
            if (Array.isArray(group.samples)) {
              for (const sample of group.samples.slice(0,3)) {
                appendExcerpt(excerptContent, sample.excerpt, sample[sv ? "sv" : "en"]);
              }
            }
            if (Array.isArray(group.excerpts)) {
              for (const excerpt of group.excerpts.slice(0,2)) appendExcerpt(excerptContent, excerpt);
            }
            if (excerptContent.childElementCount) {
              const disclosure = document.createElement("details");
              disclosure.style.cssText = "margin-top:.55rem;font-weight:400;font-size:.76rem;";
              const summary = document.createElement("summary");
              summary.style.cssText = "cursor:pointer;color:#a84940;font-weight:600;";
              summary.textContent = sv ? "Visa utdrag" : "View excerpts";
              disclosure.append(summary, excerptContent);
              body.append(disclosure);
            }
            if (group.detail) {
              const detail = document.createElement("div");
              detail.style.cssText = "font-size:.8rem;margin-top:.4rem;";
              detail.textContent = sv ? (group.detail_sv || group.detail) : group.detail;
              body.append(detail);
            }
            if (Array.isArray(group.labels) && group.labels.length) {
              const details = document.createElement("details");
              details.style.cssText = "margin-top:.55rem;font-weight:400;font-size:.76rem;";
              const summary = document.createElement("summary");
              summary.style.cssText = "cursor:pointer;color:#a84940;font-weight:600;";
              summary.textContent = sv ? "Visa personlighetsdrag" : "View personality traits";
              const chips = document.createElement("div");
              chips.style.cssText = "display:flex;flex-wrap:wrap;gap:.3rem;margin-top:.5rem;";
              for (const entry of group.labels) {
                const chip = document.createElement("span");
                chip.style.cssText = "background:white;border:1px solid #e6dfda;border-radius:6px;padding:.2rem .4rem;";
                chip.textContent = entry[sv ? "sv" : "en"];
                chips.append(chip);
              }
              details.append(summary, chips);
              body.append(details);
            }
            if (Array.isArray(group.rows)) {
              let target = body;
              if (group.key === "motivation" && group.rows.length) {
                const details = document.createElement("details");
                details.style.cssText = "margin-top:.55rem;font-weight:400;font-size:.76rem;";
                const summary = document.createElement("summary");
                summary.style.cssText = "cursor:pointer;color:#a84940;font-weight:600;";
                summary.textContent = sv ? "Visa faktorer och värden" : "View factors and scores";
                details.append(summary);
                body.append(details);
                target = details;
                const preview = document.createElement("div");
                preview.style.cssText = "font-size:.76rem;font-weight:400;color:#615b56;margin-top:.4rem;line-height:1.55;";
                preview.textContent = group.rows.slice(0,3).map(row => row[sv ? "sv" : "en"] + ": " + row.value.toLocaleString(sv ? "sv-SE" : "en-GB") + "/5").join(" · ");
                body.insertBefore(preview, details);
              }
              for (const row of group.rows) {
                const name = labels[row.key] || row[sv ? "sv" : "en"];
                if (!name || !Number.isFinite(row.value)) continue;
                const line = document.createElement("div");
                line.style.cssText = "display:flex;justify-content:space-between;gap:.5rem;font-weight:400;color:#615b56;margin-top:.35rem;border-bottom:1px solid #ebe5e0;padding:.2rem 0;";
                const label = document.createElement("span");
                label.textContent = name;
                const value = document.createElement("strong");
                value.textContent = row.value.toLocaleString(sv ? "sv-SE" : "en-GB") + (group.key === "motivation" ? " / 5" : "");
                line.append(label,value);
                target.append(line);
              }
            }
            list.append(item);
          }
          const note = document.createElement("div");
          note.className = "text-muted small";
          note.style.cssText = "line-height:1.6;margin-top:.65rem;";
          note.textContent = sv
            ? "Visar registrerade källor som ingick i AI-anropet, inte vilka slutsatser modellen drog från varje källa. Utdragen är begränsade och hämtade från den maskerade AI-indatan. Interna instruktioner visas inte."
            : "Shows recorded sources included in the AI request, not which conclusions the model drew from each source. Excerpts are limited and taken from sanitized AI input. Internal instructions are not shown.";
          const date = document.createElement("div");
          date.className = "text-muted small";
          const captured = new Date(data.sources.captured_at);
          if (!Number.isNaN(captured.getTime())) date.textContent = (sv ? "Registrerat: " : "Recorded: ") + captured.toLocaleString(sv ? "sv-SE" : "en-GB");
          panel.replaceChildren(heading, list, date, note);
        } catch (_error) {
          panel.textContent = sv ? "Underlaget kunde inte hämtas." : "Sources could not be loaded.";
        }
      });
    }
    const visible = hasGeneratedText(output);
    if (control.hidden === visible) control.hidden = !visible;
    const version = output.textContent.trim();
    if (control.dataset.outputVersion !== version) {
      control.dataset.outputVersion = version;
      const dialog = card.querySelector(".talena-overview-source-dialog");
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

  function syncOverviewRefresh(card, sourceRoot, key, content, workspace) {
    const selectors = {
      personality: "[data-personality-ai-regenerate]",
      motivation: "[data-motivation-ai-regenerate]",
      cognitive: "[data-cognitive-interpretation-regenerate]",
    };
    const source = sourceRoot?.querySelector(selectors[key]);
    let button = card.querySelector("[data-overview-refresh]");
    if (!source || !sourceRoot.dataset.regenerateUrl) {
      if (button) button.hidden = true;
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
      button.addEventListener("click", () => {
        const currentRoot = workspace.querySelector(sourceRoot.matches("[data-personality-ai-root]") ? "[data-personality-ai-root]" : sourceRoot.matches("[data-motivation-ai-root]") ? "[data-motivation-ai-root]" : "[data-cognitive-interpretation-root]");
        const trigger = currentRoot?.querySelector(selectors[key]);
        if (!trigger || trigger.disabled) return;
        if (!window.confirm(sv ? "Vill du uppdatera denna AI-tolkning? Den befintliga tolkningen ersätts." : "Update this AI interpretation? The existing interpretation will be replaced.")) return;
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
        if (content) content.classList.toggle("d-none", !value);
        if (empty) empty.classList.toggle("d-none", Boolean(value));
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
  function scan() {
    if (!document.querySelector("[data-candidate-insights-workspace]")) return;
    document.querySelectorAll("[data-candidate-insights-workspace]").forEach(removeLegacyKickers);
    syncOverviewInterpretations();
    RULES.forEach((rule) => markRule(...rule));
    document.querySelectorAll("[data-candidate-insights-workspace] [data-overview-interpretation-card]").forEach(syncOverviewMenu);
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
      [data-overview-interpretation-card] { position:relative; }
      [data-overview-interpretation-card] .talena-ai-title-row { padding-right:34px; flex-wrap:wrap; }
      .talena-overview-actions { position:absolute; top:12px; right:12px; z-index:2; }
      .talena-overview-actions[open] { z-index:20; }
      .talena-overview-actions > summary { list-style:none; display:grid; place-items:center; width:30px; height:30px; border:1px solid #e6dfda; border-radius:8px; background:#fff; color:#615b56; cursor:pointer; font-size:22px; line-height:1; }
      .talena-overview-actions > summary::-webkit-details-marker { display:none; }
      .talena-overview-actions__items { position:absolute; right:0; top:36px; width:214px; max-width:calc(100vw - 48px); padding:5px; background:#fff; border:1px solid #e6dfda; border-radius:11px; box-shadow:0 6px 22px #29201c16; }
      [data-overview-interpretation-card] .talena-overview-actions__items > .talena-overview-actions__item { display:flex; align-items:center; justify-content:flex-start; gap:10px; width:100%; min-height:36px; box-sizing:border-box; text-align:left; padding:8px 10px; margin:0; border:0; background:transparent; color:#423936; font:inherit; font-size:.78rem; font-weight:500; line-height:1.35; text-decoration:none; border-radius:6px; cursor:pointer; box-shadow:none; }
      .talena-overview-actions__icon { width:16px; height:16px; flex:0 0 16px; color:#a84940; }
      [data-overview-interpretation-card] .talena-overview-actions__items > .talena-overview-actions__item:hover:not(:disabled) { background:#fff2ef; color:#a84940; }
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
