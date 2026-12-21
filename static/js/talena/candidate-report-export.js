/* #359: report types for the current authorised candidate; reusable by #360.
 * PDF rendering is entirely client side. It never sends assessment data to
 * Sova/OpenAI or fetches another person's/project's report.
 */
(() => {
  "use strict";
  if (window.TalenaCandidateReports) return;
  // Candidate sheets are loaded by AJAX into an offcanvas *after* page load.
  // Keep a stable export API and bind it to the currently displayed sheet.
  let workspace = null;
  let observer = null;
  const sv = (document.documentElement.lang || "").toLowerCase().startsWith("sv");
  const copy = sv ? {
    action: "Ladda ner PDF-rapport", overviewAction: "Skriv ut eller spara översikten som PDF",
    busy: "Skapar PDF…", overviewSuccess: "Välj Spara som PDF i utskriftsdialogen.",
    unavailable: "PDF tillgänglig när innehållet är klart.",
    outdated: "Uppdatera tolkningen före export.",
    error: "PDF:en kunde inte skapas. Försök igen.",
    success: "PDF-rapporten har laddats ner.",
    wordBusy: "Skapar Word-dokument…", wordError: "Word-dokumentet kunde inte skapas. Försök igen.",
    wordSuccess: "Word-dokumentet har laddats ner.",
    pdfChoice: "Ladda ner som PDF", wordChoice: "Ladda ner som Word"
  } : {
    action: "Download PDF report", overviewAction: "Print or save the overview as a PDF",
    busy: "Creating PDF…", overviewSuccess: "Choose Save as PDF in the print dialog.",
    unavailable: "PDF available when the content is ready.",
    outdated: "Update the interpretation before exporting.",
    error: "The PDF could not be created. Please try again.",
    success: "PDF report downloaded.",
    wordBusy: "Creating Word document…", wordError: "The Word document could not be created. Please try again.",
    wordSuccess: "Word document downloaded.",
    pdfChoice: "Download as PDF", wordChoice: "Download as Word"
  };
  const title = sv ? {
    overview: "Överblick", personality: "Personlighet", motivation: "Motivation",
    cognitive: "Färdighet", results: "Resultat",
    interpretation: "AI-tolkning", questions: "Intervjufrågor",
    "candidate-reflection": "Kandidatens reflektioner",
    "team-report": "Individuell teamprofil",
    "communication-styles-report": "Kommunikationsstilar",
    "leadership-report": "Ledarskapsrapport", "derailment-report": "Urspårningsrapport",
    "personality-detailed-results": "Personlighet · Karaktärsdrags- och indikatorprofil",
    "personality-quick-results": "Personlighet · Karaktärsdragsprofil",
    "personality-summary-results": "Personlighet · Resultatsammanfattning",
    "personality-response-styles": "Svarsstilar",
    "combined-interview-questions": "Alla intervjufrågor",
    "prepare-interview": "Inför intervju", "after-overview": "Helhetsbild",
    "after-interview": "Intervjusammanfattning",
    "manager-report": "Chefsrapport"
  } : {
    overview: "Overview", personality: "Personality", motivation: "Motivation",
    cognitive: "Skills", results: "Results",
    interpretation: "AI interpretation", questions: "Interview questions",
    "candidate-reflection": "Candidate reflections",
    "team-report": "Individual team profile",
    "communication-styles-report": "Communication styles",
    "leadership-report": "Leadership report", "derailment-report": "Derailment report",
    "personality-detailed-results": "Personality · Trait and indicator profile",
    "personality-quick-results": "Personality · Trait profile",
    "personality-summary-results": "Personality · Results summary",
    "personality-response-styles": "Response styles",
    "combined-interview-questions": "All interview questions",
    "prepare-interview": "Prepare for interview", "after-overview": "Overall picture",
    "after-interview": "Interview summary",
    "manager-report": "Manager report"
  };
  const registry = [
    { id: "overview", selector: "#candidate-insights-panel-overview",
      ready: element => element.textContent.trim().length > 160 },
    ...["personality", "motivation", "cognitive"].flatMap(area =>
      ["results", "interpretation", "questions", "candidate-reflection"].map(part => ({
        id: area + "-" + part, selector: "#" + area + "-subpanel-" + part,
        label: title[area] + " · " + title[part],
        ready: element => {
          if (part === "results" || part === "candidate-reflection")
            return element.textContent.trim().length > 80;
          const result = element.querySelector('[data-has-result="true"]');
          return !!result && !["outdated", "generating"].includes(result.dataset.status)
            && element.textContent.trim().length > 80;
        },
        outdated: element => !!element.querySelector('[data-has-result="true"][data-status="outdated"]')
      }))
    ),
    // Report-package exports must be independent of which of the three
    // Personality results tabs happens to be open on screen.
    // Unlike "personality-results" (the existing full-tab PDF action),
    // each entry clones only its own rendered subview and removes its hidden
    // attribute in copyContent without touching the live candidate page.
    { id: "personality-detailed-results", packageOnly: true,
      selector: "#personality-detailed-view",
      ready: element => !!element.querySelector(".personality-trait-card") },
    { id: "personality-quick-results", packageOnly: true,
      selector: "#personality-quick-view",
      ready: element => !!element.querySelector(".personality-quick-row") },
    { id: "personality-summary-results", packageOnly: true,
      selector: "#personality-descriptions-view",
      ready: element => !!element.querySelector(".personality-description-quick-row") },
    { id: "team-report", selector: "#reports-subpanel-team-report",
      ready: element => !!element.querySelector(".team-styles-section") },
    { id: "communication-styles-report", selector: "#reports-subpanel-communication-styles",
      ready: element => !!element.querySelector(
        ".communication-styles-report__self-card, .communication-styles-report__other-card"
      ) },
    { id: "leadership-report", selector: "#reports-subpanel-leadership-report",
      ready: element => !!element.querySelector(".leadership-report__score-overview") },
    { id: "derailment-report", selector: "#reports-subpanel-derailment-report",
      ready: element => !!element.querySelector(".derailment-report__overview") },
    // #483: Export from Personality > Results > Response styles, NEVER from
    // the separately rendered "Communication strategy" in Before interview.
    // This preserves the page's "Response styles" heading, supporting guidance
    // and "Possible nuances to explore" under the correct personality tab.
    { id: "personality-response-styles",
      selector: "#personality-response-styles-view",
      ready: element => !!element.querySelector(".response-styles-header") &&
        !element.querySelector("[data-response-styles-unavailable]") },
    // Independent report: reuse the complete, already-rendered interview guide
    // from this candidate only, without duplicating Communication strategy.
    { id: "combined-interview-questions",
      selector: "#candidate-insights-panel-prepare-interview [data-combined-questions-root]",
      ready: element => !!element.querySelector(".combined-question-sections") &&
        !!element.querySelector(".personality-question-card, .interview-static-questions__item") },
    { id: "prepare-interview",
      selector: "#candidate-insights-panel-prepare-interview [data-pre-interview-response-styles]",
      ready: element => !!element.querySelector(
        '[data-static-profile-status]:not([data-static-profile-status="unavailable"]), ' +
        '[data-static-social-desirability]:not([data-static-social-desirability="unavailable"]), ' +
        '[data-profile-contrast-id]'
      ) },
    ...[["overview","after-overview"]]
      .map(([panel, id]) => ({
        id, selector: '[data-after-interview-tab-panel="' + panel + '"] .after-interview-tab-card',
        ready: element => {
          // Helhetsbild has a separate structured renderer (#355), not
          // necessarily the legacy .after-interview-tab-card__body hook.
          if (id === "after-overview") {
            const current = element.querySelector(".after-interview-overall__synthesis");
            const legacy = element.querySelector(".after-interview-overall__legacy .after-interview-tab-card__body");
            return !element.querySelector(".after-interview-overall__source-warning") &&
              (!!current || (!!legacy && legacy.textContent.trim().length > 80));
          }
          const body = element.querySelector(".after-interview-tab-card__body");
          return !!body && !body.classList.contains("after-interview-tab-empty") &&
            body.textContent.trim().length > 80;
        }
      })),
    { id: "manager-report", selector: '[data-after-interview-tab-panel="managerReport"] .after-interview-manager-report',
      existingButton: true, ready: element =>
        !element.hidden && !![...element.querySelectorAll(".after-interview-manager-report__actions button")]
          .find(button => !button.disabled && /pdf/i.test(button.getAttribute("aria-label") || "")) }
  ];
  registry.forEach(item => { item.label ||= title[item.id]; });
  const byId = new Map(registry.map(item => [item.id, item]));
  const getSource = item =>
    workspace && workspace.isConnected !== false
      ? workspace.querySelector(item.selector) : null;
  function isReady(item) {
    const source = getSource(item);
    if (!source) return false;
    try { return Boolean(item.ready(source)); } catch (_) { return false; }
  }
  // #360: first and last name are rendered by Django on the *current*
  // authorised candidate sheet. Do not fall back to the title text, because
  // it may display an email address for candidates without a recorded name.
  function safeFilenamePart(value) {
    return Array.from(String(value || "").normalize("NFC")
      .replace(/[\u0000-\u001F\u007F-\u009F\u200B-\u200F\u202A-\u202E\u2066-\u2069<>:"/\\|?*]/g, " ")
      .replace(/\s+/g, " ")
      .trim()).slice(0, 90).join("").replace(/[.\s-]+$/g, "");
  }
  function candidateExportName() {
    if (!workspace || workspace.isConnected === false ||
        document.querySelector?.("[data-candidate-insights-workspace]") !== workspace) return "";
    const sheet = workspace.closest(".candidate-sheet-layout");
    const identity = sheet?.querySelector(".candidate-profile-name[data-report-export-name]");
    return safeFilenamePart(identity?.getAttribute("data-report-export-name"));
  }
  function reportFilename(item) {
    const name = candidateExportName();
    const reportTitle = safeFilenamePart(item.label.replace(/\s*·\s*/g, " - "));
    return name && reportTitle
      ? name + " - " + reportTitle + ".pdf"
      : "talena-" + item.id + ".pdf";
  }
  function reportWordFilename(item) {
    return reportFilename(item).replace(/\.pdf$/i, ".docx");
  }
  function xmlEscape(value) {
    return String(value || "").replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&apos;");
  }
  function wordParagraph(text, style = "BodyText", listId = null) {
    const lines = String(text || "").split(/\n+/).map(line => line.trim()).filter(Boolean);
    if (!lines.length) return "";
    const list = listId
      ? '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="' + listId + '"/></w:numPr>'
      : "";
    const runs = lines.map((line, index) =>
      (index ? "<w:r><w:br/></w:r>" : "") +
      "<w:r><w:t xml:space=\"preserve\">" + xmlEscape(line) + "</w:t></w:r>"
    ).join("");
    return "<w:p><w:pPr><w:pStyle w:val=\"" + style + "\"/>" + list +
      "</w:pPr>" + runs + "</w:p>";
  }
  function wordText(node) {
    return (node?.innerText || node?.textContent || "").replace(/\s+/g, " ").trim();
  }
  function wordBlocks(reportContent, label) {
    const blocks = [];
    let listId = 0;
    const root = reportContent.querySelector(".combined-question-sections");
    if (!root) throw Error(copy.wordError);
    const description = reportContent.querySelector(".combined-questions-main-header p");
    blocks.push({text: sv ? "INTERVJUGUIDE" : "INTERVIEW GUIDE", style:"Eyebrow"});
    blocks.push({text:label, style:"Title"});
    if (description && wordText(description)) blocks.push({text:wordText(description), style:"Subtitle"});

    root.querySelectorAll(":scope > section").forEach(section => {
      const heading = section.querySelector(".combined-question-section__title");
      if (heading) blocks.push({text:wordText(heading), style:"Heading1"});
      const sectionDescription = section.querySelector(".combined-question-section__header p");
      if (sectionDescription && wordText(sectionDescription))
        blocks.push({text:wordText(sectionDescription), style:"BodyText"});

      const guidance = section.querySelector(".interview-section-guidance");
      if (guidance) {
        const guidanceTitle = guidance.querySelector(".personality-questions-context-note__title");
        if (guidanceTitle) blocks.push({text:wordText(guidanceTitle), style:"Heading2"});
        guidance.querySelectorAll("[data-interview-common-guidance], .flex-grow-1 > div:not(.personality-questions-context-note__title)")
          .forEach(node => {
            if (node.querySelector(".personality-questions-context-note__title") &&
                !node.matches("[data-interview-common-guidance]")) return;
            const text = wordText(node);
            if (text) blocks.push({text, style:"BodyText"});
          });
        const transitionTitle = guidance.querySelectorAll(".personality-questions-context-note__title")[1];
        const transition = guidance.querySelector(".fst-italic");
        if (transitionTitle) blocks.push({text:wordText(transitionTitle), style:"Label"});
        if (transition) blocks.push({text:wordText(transition), style:"BodyText"});
      }

      const staticQuestions = section.querySelector(".interview-static-questions");
      if (staticQuestions) {
        const staticTitle = staticQuestions.querySelector(".interview-static-questions__title");
        if (staticTitle) blocks.push({text:wordText(staticTitle), style:"Heading2"});
        const group = ++listId;
        staticQuestions.querySelectorAll(".interview-static-questions__item").forEach(item => {
          const question = wordText(item.querySelector(".interview-static-questions__text") || item);
          if (question) blocks.push({text:question, style:"ListItem", listId:group});
        });
      }

      const aiHeading = section.querySelector(".interview-ai-question-heading");
      if (aiHeading) blocks.push({text:wordText(aiHeading), style:"Heading2"});
      const cards = [...section.querySelectorAll(".personality-question-card")];
      if (cards.length) {
        const group = ++listId;
        cards.forEach(card => {
          const question = wordText(card.querySelector(".personality-question-card__text"));
          if (question) blocks.push({text:question, style:"ListItem", listId:group});
          const traits = card.querySelector(".personality-question-card__traits");
          if (traits && wordText(traits))
            blocks.push({text:(sv ? "Fokus: " : "Focus: ") + wordText(traits), style:"Label"});
          card.querySelectorAll(".personality-question-card__detail").forEach(detail => {
            const title = detail.querySelector(".personality-question-card__detail-title");
            const text = detail.querySelector(".personality-question-card__detail-text");
            if (title && wordText(title)) blocks.push({text:wordText(title), style:"Label"});
            if (text && wordText(text)) blocks.push({text:wordText(text), style:"BodyText"});
          });
        });
      }
    });

    const disclaimer = reportContent.querySelector(".purpose-fit-disclaimer");
    if (disclaimer) {
      const text = wordText(disclaimer);
      if (text) blocks.push({text, style:"BodyText"});
    }
    return {
      paragraphs: blocks.map(block => wordParagraph(block.text, block.style, block.listId)).join(""),
      listCount: listId
    };
  }
  async function exportWord(id) {
    const item = byId.get(id);
    if (id !== "combined-interview-questions" || !item || !isReady(item))
      throw Error(copy.unavailable);
    if (exporting) throw Error(copy.busy);
    if (!window.TalenaReportPackageCore?.ensure) throw Error(copy.wordError);
    const downloadName = reportWordFilename(item);
    exporting = true;
    try {
      await window.TalenaReportPackageCore.ensure("zip");
      const content = await copyContent(getSource(item), id);
      const wordDocument = wordBlocks(content, item.label);
      const paragraphs = wordDocument.paragraphs;
      const zip = new window.JSZip();
      zip.file("[Content_Types].xml",
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' +
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
        '<Default Extension="xml" ContentType="application/xml"/>' +
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>' +
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>' +
        '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/></Types>');
      zip.file("_rels/.rels",
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>');
      zip.file("word/styles.xml",
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">' +
        '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Aptos" w:hAnsi="Aptos"/><w:lang w:val="' + (sv ? "sv-SE" : "en-US") + '"/></w:rPr></w:rPrDefault>' +
        '<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>' +
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>' +
        '<w:rPr><w:rFonts w:ascii="Aptos" w:hAnsi="Aptos"/><w:sz w:val="21"/></w:rPr></w:style>' +
        '<w:style w:type="paragraph" w:styleId="Eyebrow"><w:name w:val="Eyebrow"/><w:basedOn w:val="Normal"/>' +
        '<w:pPr><w:spacing w:after="80"/></w:pPr><w:rPr><w:b/><w:sz w:val="17"/><w:caps/></w:rPr></w:style>' +
        '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/>' +
        '<w:pPr><w:keepNext/><w:spacing w:after="100"/></w:pPr><w:rPr><w:b/><w:sz w:val="38"/></w:rPr></w:style>' +
        '<w:style w:type="paragraph" w:styleId="Subtitle"><w:name w:val="Subtitle"/><w:basedOn w:val="Normal"/>' +
        '<w:pPr><w:spacing w:after="300"/></w:pPr><w:rPr><w:sz w:val="22"/></w:rPr></w:style>' +
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:qFormat/>' +
        '<w:pPr><w:keepNext/><w:spacing w:before="340" w:after="100"/><w:outlineLvl w:val="0"/></w:pPr>' +
        '<w:rPr><w:b/><w:sz w:val="30"/></w:rPr></w:style>' +
        '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:qFormat/>' +
        '<w:pPr><w:keepNext/><w:spacing w:before="220" w:after="70"/><w:outlineLvl w:val="1"/></w:pPr>' +
        '<w:rPr><w:b/><w:sz w:val="23"/></w:rPr></w:style>' +
        '<w:style w:type="paragraph" w:styleId="ListItem"><w:name w:val="List Item"/><w:basedOn w:val="Normal"/>' +
        '<w:pPr><w:keepNext/><w:spacing w:before="120" w:after="80"/></w:pPr>' +
        '<w:rPr><w:b/><w:sz w:val="22"/></w:rPr></w:style>' +
        '<w:style w:type="paragraph" w:styleId="Label"><w:name w:val="Label"/><w:basedOn w:val="Normal"/>' +
        '<w:pPr><w:keepNext/><w:spacing w:before="80" w:after="20"/><w:ind w:left="420"/></w:pPr>' +
        '<w:rPr><w:b/><w:sz w:val="19"/></w:rPr></w:style>' +
        '<w:style w:type="paragraph" w:styleId="BodyText"><w:name w:val="Body Text"/><w:basedOn w:val="Normal"/>' +
        '<w:pPr><w:spacing w:after="100"/><w:ind w:left="420" w:right="140"/></w:pPr>' +
        '<w:rPr><w:sz w:val="20"/></w:rPr></w:style>' +
        '</w:styles>');
      zip.file("word/_rels/document.xml.rels",
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>' +
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/></Relationships>');
      const numbering = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
        '<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">' +
        '<w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="singleLevel"/>' +
        '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/>' +
        '<w:lvlJc w:val="left"/><w:pPr><w:tabs><w:tab w:val="num" w:pos="420"/></w:tabs>' +
        '<w:ind w:left="420" w:hanging="240"/></w:pPr></w:lvl></w:abstractNum>'];
      for (let listId = 1; listId <= wordDocument.listCount; listId++)
        numbering.push('<w:num w:numId="' + listId + '"><w:abstractNumId w:val="0"/></w:num>');
      numbering.push('</w:numbering>');
      zip.file("word/numbering.xml", numbering.join(""));
      zip.file("word/document.xml",
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' +
        paragraphs +
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>' +
        '</w:body></w:document>');
      const blob = await zip.generateAsync({type:"blob",
        mimeType:"application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        compression:"DEFLATE", compressionOptions:{level:3}});
      const url = URL.createObjectURL(blob);
      const link = create("a");
      try {
        link.href = url; link.download = downloadName; document.body.append(link);
        link.click(); link.remove();
      } finally { window.setTimeout(() => URL.revokeObjectURL(url), 30000); }
      return blob;
    } finally { exporting = false; }
  }
  function getPackageFilename(format) {
    if (!["pdf", "zip"].includes(format)) throw Error("Unsupported package format");
    const name = candidateExportName();
    const label = format === "zip"
      ? (sv ? "Rapporter" : "Reports")
      : (sv ? "Rapportpaket" : "Report package");
    return name
      ? name + " - " + label + "." + format
      : "talena-" + (format === "zip" ? "rapporter.zip" : "rapportpaket.pdf");
  }
  function getAvailableReports() {
    return registry.filter(isReady).map(item =>
      ({ id: item.id, title: item.label, filename: reportFilename(item) }));
  }
  const create = (tag, css = "", content = null) => {
    const node = document.createElement(tag);
    if (css) node.className = css;
    if (content !== null) node.textContent = content;
    return node;
  };
  function getReportBrandColors() {
    const branding = workspace?.querySelector("[data-final-output-root]")?.dataset || {};
    const primary = /^#[0-9a-f]{6}$/i.test(branding.managerReportBrandPrimary || "")
      ? branding.managerReportBrandPrimary : "#FF6F61";
    const channels = primary.slice(1).match(/.{2}/g).map(channel => parseInt(channel, 16));
    const tint = alpha => `rgba(${channels[0]}, ${channels[1]}, ${channels[2]}, ${alpha})`;
    return {
      primary,
      light: /^#[0-9a-f]{6}$/i.test(branding.managerReportBrandLight || "")
        ? branding.managerReportBrandLight : "#FFF0ED",
      tint10: tint(0.10),
      tint11: tint(0.11),
      tint14: tint(0.14),
      tint30: tint(0.30),
      tint72: tint(0.72),
      tint16: tint(0.16),
      tint17: tint(0.17),
      tint18: tint(0.18),
      tint22: tint(0.22),
      tint24: tint(0.24),
      tint25: tint(0.25),
      tint38: tint(0.38),
      tint40: tint(0.40)
    };
  }
  function coverFor(item) {
    const branding = workspace.querySelector("[data-final-output-root]")?.dataset || {};
    const primary = /^#[0-9a-f]{6}$/i.test(branding.managerReportBrandPrimary || "")
      ? branding.managerReportBrandPrimary : "#FF6F61";
    const cover = create("div", "talena-team-pdf-cover talena-candidate-pdf-cover");
    cover.style.setProperty("--team-pdf-primary", primary);
    const focus = Number(branding.managerReportBrandFocus);
    cover.style.backgroundPosition = "center " +
      (Number.isFinite(focus) ? Math.min(100, Math.max(0, focus)) : 50) + "%";
    if (branding.managerReportBrandCover) {
      // Use only a trusted, server-rendered branding URL from this page.
      cover.style.backgroundImage = 'linear-gradient(180deg,rgba(0,0,0,.15),rgba(0,0,0,.72)),url("' +
        branding.managerReportBrandCover.replace(/["\\]/g, "") + '")';
    }
    const brand = create("div", "talena-team-pdf-cover-brand");
    if (branding.managerReportBrandLogo) {
      const logo = create("img");
      logo.src = branding.managerReportBrandLogo;
      logo.alt = "";
      brand.append(logo);
    } else {
      brand.classList.add("talena-team-pdf-cover-brand-fallback");
      brand.textContent = branding.managerReportBrandCompany || "Talena";
    }
    // Only the already visible candidate identity from this exact card may
    // be printed; no query or identifier lookup crosses the current project.
    const candidateName = candidateExportName();
    const caption = create("div", "talena-team-pdf-cover-title");
    caption.append(create("div", "talena-team-pdf-cover-line"),
      create("p", "talena-team-pdf-cover-kicker", "Talena"),
      create("h1", "", item.label),
      create("p", "", candidateName || branding.managerReportBrandCompany || "Talena"));
    cover.append(brand, caption);
    return cover;
  }
  async function copyContent(source, reportId) {
    const clone = source.cloneNode(true);
    clone.removeAttribute("hidden");
    clone.classList.remove("d-none");
    clone.style.display = "block";
    const setBackground = (node, color) => {
      if (color) node.style.setProperty("background", color, "important");
    };
    const setSelectedMarkerRing = node => {
      // html2canvas can miss CSS outlines on the selected score marker.
      // Draw the white separation and area-colour ring with box-shadow in
      // the PDF clone so the selected marker keeps its border when exported.
      node.style.setProperty("border-radius", "999px", "important");
      node.style.setProperty("box-shadow", "0 0 0 2px #fff, 0 0 0 3px var(--personality-area-accent, #b85d53)", "important");
      node.style.setProperty("outline", "none", "important");
    };

    if (reportId === "combined-interview-questions") {
      // Export every area, not only the active on-screen interview tab.
      clone.querySelectorAll(".interview-area-tabs").forEach(node => node.remove());
      clone.querySelectorAll(".interview-area-inactive").forEach(node => node.classList.remove("interview-area-inactive"));
      clone.querySelectorAll(".interview-guidance-disclosure").forEach(node => {
        node.open = true;
        node.querySelector("summary")?.remove();
      });
    }

    if (reportId === "personality-results") {
      // The profile already has its own meaningful title. Remove the generic
      // eyebrow injected into the live screen, without changing that screen.
      clone.querySelectorAll(".candidate-section-eyebrow").forEach(node => node.remove());
    }

    if (["personality-results", "personality-detailed-results"].includes(reportId)) {
      // Resolve brand colors directly on the cloned graphs before data-score
      // attributes are stripped. Inline important colors also beat the legacy
      // coral rules in the screen stylesheets.
      clone.querySelectorAll(".personality-graph__segment").forEach(segment => {
        if (segment.classList.contains("personality-graph__segment--selected")) {
          setBackground(segment, "var(--personality-area-accent, var(--talena-chart-accent))");
          setSelectedMarkerRing(segment);
        } else if (segment.classList.contains("personality-graph__segment--filled")) {
          setBackground(segment, "var(--personality-area-fill, var(--talena-chart-accent-fill))");
        } else {
          setBackground(segment, "#e8e7e5");
        }
      });
      clone.querySelectorAll(".personality-indicator-scale__side").forEach(side => {
        [...side.querySelectorAll(".personality-indicator-scale__segment")].forEach(segment => {
          if (segment.classList.contains("personality-indicator-scale__segment--selected")) {
            setBackground(segment, "var(--personality-area-accent, var(--talena-chart-accent))");
            setSelectedMarkerRing(segment);
          } else if (segment.classList.contains("personality-indicator-scale__segment--filled")) {
            setBackground(segment, "var(--personality-area-fill, var(--talena-chart-accent-fill))");
          } else {
            setBackground(segment, "#e8e7e5");
          }
        });
      });
      clone.querySelectorAll(".personality-trait-card__summary-label").forEach(label => {
        label.style.setProperty("color", "#514a46", "important");
      });
    }

    // The combined question guide is its own selectable report. Svarsstilar
    // remains a clean standalone report and never embeds those questions.

    if (["personality-results", "personality-quick-results"].includes(reportId)) {
      // The web quick-profile colours its middle-to-score path with CSS
      // :has([data-score]). The PDF clone later strips data-* attributes,
      // so those web selectors cannot work on the exported copy. Resolve
      // the path first and mark its segments with export-only classes.
      clone.querySelectorAll(".personality-quick-scale").forEach(scale => {
        const segments = [...scale.querySelectorAll(".personality-quick-scale__segment")];
        const selectedSegment = segments.find(segment =>
          segment.classList.contains("personality-quick-scale__segment--selected")
        );
        const selected = Number(selectedSegment?.getAttribute("data-score"));
        if (!selectedSegment || !Number.isInteger(selected) || selected < 1 || selected > 10) return;
        segments.forEach(segment => {
          const score = Number(segment.getAttribute("data-score"));
          if (!Number.isInteger(score) || score < 1 || score > 10) return;
          const betweenMiddleAndScore = selected <= 5
            ? score >= selected && score <= 5
            : score >= 6 && score <= selected;
          if (betweenMiddleAndScore) segment.classList.add("talena-personality-pdf-path");
          if (segment === selectedSegment) {
            segment.classList.add("talena-personality-pdf-selected");
            setSelectedMarkerRing(segment);
          }
        });
      });
    }

    if (["motivation-questions", "cognitive-questions", "personality-questions",
      "combined-interview-questions"].includes(reportId)) {
      // Both question guides share the same print-only layout. The interview
      // note editor is interactive UI, not part of a printable
      // interview guide. Do not export its hints, privacy-field warnings or
      // empty textareas. Never change the live form or its saved answers.
      clone.querySelectorAll(
        "[data-interview-question-note-field], .interview-question-note"
      ).forEach(editor => editor.remove());

      // Compact report headings: keep the interview instructions explaining
      // the origin of the questions, but drop decorative AI status labels.
      clone.querySelectorAll(
        ".talena-ai-generated-badge, .talena-ai-field-badge"
      ).forEach(badge => badge.remove());
      clone.querySelectorAll(".insight-summary-kicker").forEach(kicker => {
        if (/^(?:AI-generated insight|AI-genererad insikt|AI-generated|AI-genererat)$/i.test(
          (kicker.textContent || "").trim()
        )) kicker.remove();
      });
    }

    if (reportId === "cognitive-interpretation") {
      // Keep all interpretation sections and the reviewer-responsibility
      // explanation. Only hide AI provenance tags in this exported PDF clone.
      clone.querySelectorAll(
        ".talena-ai-generated-badge, .talena-ai-field-badge, " +
        ".talena-ai-personality-help"
      ).forEach(badge => badge.remove());
      clone.querySelectorAll(".insight-summary-kicker").forEach(kicker => {
        if (/^(?:AI-generated insight|AI-genererad insikt|AI-generated|AI-genererat)$/i.test(
          (kicker.textContent || "").trim()
        )) kicker.remove();
      });
    }

    if (reportId === "motivation-interpretation") {
      // PDF-only presentation: the report still contains the full
      // interpretation and the "About the AI interpretation" evidence note.
      // Remove just the small provenance UI badges injected on screen.
      clone.querySelectorAll(
        ".talena-ai-generated-badge, .talena-ai-field-badge, " +
        ".talena-ai-personality-help"
      ).forEach(badge => badge.remove());
      // The old template eyebrow may still be visible if the on-screen
      // badge initializer has not run. Never remove a section title or text.
      clone.querySelectorAll(".insight-summary-kicker").forEach(kicker => {
        if (/^(?:AI-generated insight|AI-genererad insikt|AI-generated|AI-genererat)$/i.test(
          (kicker.textContent || "").trim()
        )) kicker.remove();
      });
    }

    if (reportId === "overview") {
      // Screen-only AI interpretations are not part of the result-led PDF.
      // Keep the source sheet unchanged so users can still view those notes.
      clone.querySelector(".talena-overview-interpretations")?.remove();

      // On screen the entire Motivation/Skills card is a navigation BUTTON.
      // Generic PDF cleanup removes buttons and, previously, their complete
      // result content. Turn them into noninteractive report sections first.
      clone.querySelectorAll(".candidate-result-overview__area").forEach(button => {
        const reportCard = create("div", button.className);
        while (button.firstChild) reportCard.append(button.firstChild);
        button.replaceWith(reportCard);
      });
      // "View profile" buttons/links are navigation, not report content.
      clone.querySelectorAll(".candidate-result-overview__open").forEach(link => link.remove());
      const description = clone.querySelector(".ai-overview-header__content p");
      if (description) {
        description.textContent = sv
          ? "Sammanställning av tillgängliga testresultat inom personlighet, motivation och färdighet."
          : "Summary of available personality, motivation and ability assessment results.";
      }

      // html2canvas does not consistently paint the conic-gradient used by
      // the on-screen percentile ring. Draw the same track and progress as
      // inline SVG in the isolated PDF clone; the live candidate sheet stays
      // untouched.
      const svgNamespace = "http://www.w3.org/2000/svg";
      const brandPrimary = getReportBrandColors().primary;
      clone.querySelectorAll(".candidate-result-overview__skill-ring").forEach(ring => {
        let percentile = Number.parseFloat(ring.style.getPropertyValue("--percentile"));
        if (!Number.isFinite(percentile)) percentile = 0;
        percentile = Math.max(0, Math.min(100, percentile));

        ring.style.setProperty("background", "transparent", "important");
        const svg = document.createElementNS(svgNamespace, "svg");
        svg.setAttribute("viewBox", "0 0 100 100");
        svg.setAttribute("aria-hidden", "true");
        svg.style.cssText = "position:absolute;inset:0;width:100%;height:100%;z-index:0;pointer-events:none;";
        const circumference = 2 * Math.PI * 43;
        const track = document.createElementNS(svgNamespace, "circle");
        track.setAttribute("cx", "50");
        track.setAttribute("cy", "50");
        track.setAttribute("r", "43");
        track.setAttribute("fill", "none");
        track.setAttribute("stroke", "#ece8e5");
        track.setAttribute("stroke-width", "12");
        svg.append(track);

        if (!ring.classList.contains("is-empty") && percentile > 0) {
          const progress = document.createElementNS(svgNamespace, "circle");
          progress.setAttribute("cx", "50");
          progress.setAttribute("cy", "50");
          progress.setAttribute("r", "43");
          progress.setAttribute("fill", "none");
          progress.setAttribute("stroke", brandPrimary);
          progress.setAttribute("stroke-width", "12");
          progress.setAttribute("stroke-linecap", "round");
          progress.setAttribute("stroke-dasharray",
            String(circumference * percentile / 100) + " " + String(circumference));
          progress.setAttribute("transform", "rotate(-90 50 50)");
          svg.append(progress);
        }
        ring.insertBefore(svg, ring.firstChild);
      });
    }

    const liveCanvases = source.querySelectorAll("canvas");
    const clonedCanvases = clone.querySelectorAll("canvas");
    for (const [index, canvas] of [...clonedCanvases].entries()) {
      // Inactive optional panels are removed below. They must not block
      // export just because their hidden canvases were never rendered.
      if (canvas.closest('[hidden], .d-none')) continue;
      const live = liveCanvases[index];
      const motivationRose =
        reportId === "motivation-results" &&
        canvas.matches("[data-motivation-rose-chart]");
      let imageData;
      if (motivationRose &&
          (!live?._motivationRoseChartInstance || !live.width || !live.height)) {
        // The Motivation tab may never have been opened. Use the same Chart.js
        // renderer on an offscreen clone of the current authorised report,
        // preserving every factor, score and domain in the existing DOM.
        if (!window.TalenaPdfMotivationRose?.render) {
          throw Error("Chart not ready");
        }
        imageData = await window.TalenaPdfMotivationRose.render(source);
        // Do not print the original "Preparing motivation overview" loader.
        clone.querySelector("[data-motivation-rose-chart-empty]")?.remove();
      } else {
        if (!live || !live.width || !live.height) throw Error("Chart not ready");
        imageData = live.toDataURL("image/png");
      }
      const image = create("img", "talena-candidate-pdf-chart");
      image.src = imageData;
      canvas.replaceWith(image);
    }
    clone.querySelectorAll("details").forEach(details => { details.open = true; });
    // aria-hidden is an accessibility attribute, NOT a CSS visibility rule.
    // The personality indicator's decorative centre-line has aria-hidden=true
    // yet occupies the middle column of a 3-column chart grid. Removing it
    // collapses the right-hand five STEN steps into a one-pixel column.
    // Preserve visible decorative layout nodes; strip aria-* attributes below.
    clone.querySelectorAll(
      'button, form, input, textarea, select, script, iframe, video, audio, ' +
      '[data-candidate-pdf-toolbar], .modal, .offcanvas, [hidden], .d-none, [contenteditable]'
    ).forEach(element => element.remove());
    clone.querySelectorAll("a").forEach(link => {
      const plain = create("span", link.className, link.textContent || "");
      link.replaceWith(plain);
    });
    [clone, ...clone.querySelectorAll("*")].forEach(node => {
      [...node.attributes].forEach(attribute => {
        if (attribute.name.startsWith("data-") || attribute.name.startsWith("on") ||
          attribute.name.startsWith("aria-") ||
          ["href","title","for"].includes(attribute.name) ||
          // SVG ids may be referenced by chart fills, clips or markers.
          (attribute.name === "id" && node.namespaceURI !== "http://www.w3.org/2000/svg"))
          node.removeAttribute(attribute.name);
      });
    });
    return clone;
  }

  let exporting = false;
  async function exportReport(id, options = {}) {
    const item = byId.get(id);
    if (!item || !isReady(item)) throw Error(copy.unavailable);
    if (exporting) throw Error(copy.busy);
    if ((id !== "overview" || options.returnBlob) && !window.TalenaPdfExport?.exportSections)
      throw Error(copy.error);
    if (id === "manager-report") {
      // Public exportReport API may also be called without the inline report
      // button. Both routes need the same human-review checkpoint.
      if (!window.TalenaManagerReportReview?.confirm) throw Error(copy.error);
      const originalReport = getSource(item);
      const approved = await window.TalenaManagerReportReview.confirm(originalReport);
      if (!approved) return null; // Review chosen: no PDF, audit or success notice.
      // An AJAX candidate switch while reviewing must not export another person.
      if (!originalReport?.isConnected || getSource(item) !== originalReport)
        throw Error(copy.unavailable);
    }
    const downloadName = reportFilename(item); // freeze identity before async work
    exporting = true;
    let stage;
    try {
      let managerReportMetadata = null;
      const reportContent = await copyContent(getSource(item), id);
      if (id === "manager-report") {
        if (!window.TalenaManagerReportPdf) throw Error(copy.error);
        managerReportMetadata = await window.TalenaManagerReportPdf.prepare(workspace);
        window.TalenaManagerReportPdf.decorate(reportContent, managerReportMetadata);
      }
      // Overview is a print document, not a screen insight panel.
      // Omit the screen shell class so its rounded frame cannot enter the PDF.
      const bodyClass = id === "overview"
        ? "talena-candidate-pdf-body"
        : "talena-candidate-pdf-body candidate-insight-page";
      const body = create("main", bodyClass);
      if (id === "personality-results") {
        // The cloned profile contains its own title, "Personlighetsprofil".
        body.append(reportContent);
      } else {
        body.append(create("h1", "talena-candidate-pdf-heading", item.label),
          reportContent);
      }
      const cover = coverFor(item);
      stage = create("div", "process-page candidate-insights-workspace talena-candidate-pdf-stage");
      stage.setAttribute("data-candidate-pdf-report", item.id);
      if (item.id === "overview") {
        const brand = getReportBrandColors();
        stage.style.setProperty("--overview-brand-primary", brand.primary);
        stage.style.setProperty("--overview-brand-tint-11", brand.tint11);
        stage.style.setProperty("--overview-brand-tint-16", brand.tint16);
        stage.style.setProperty("--overview-brand-tint-18", brand.tint18);
        stage.style.setProperty("--overview-brand-tint-22", brand.tint22);
        stage.style.setProperty("--overview-brand-tint-24", brand.tint24);
        stage.style.setProperty("--talena-coral", brand.primary);
        stage.style.setProperty("--talena-coral-strong", brand.primary);
        stage.style.setProperty("--talena-chart-accent", brand.primary);
        stage.style.setProperty("--talena-chart-accent-soft", brand.light);
      }
      if (["personality-results", "personality-detailed-results"].includes(item.id)) {
        const brand = getReportBrandColors();
        stage.style.setProperty("--talena-coral", brand.primary);
        stage.style.setProperty("--talena-coral-strong", brand.primary);
        stage.style.setProperty("--talena-coral-soft", brand.light);
        stage.style.setProperty("--talena-chart-accent", brand.primary);
        stage.style.setProperty("--talena-chart-accent-soft", brand.tint72);
        stage.style.setProperty("--talena-chart-accent-fill", brand.tint72);
        stage.style.setProperty("--talena-chart-accent-tint-14", brand.tint14);
        stage.style.setProperty("--talena-chart-accent-tint-22", brand.tint22);
        stage.style.setProperty("--talena-chart-accent-tint-30", brand.tint30);
        stage.style.setProperty("--talena-chart-accent-outline", brand.tint38);
      }
      stage.append(cover, body);
      document.body.append(stage);
      await new Promise(resolve => requestAnimationFrame(resolve));
      // The standalone Overview is printed from its HTML so the browser writes
      // real, selectable text to the PDF. Report packages still use the shared
      // blob renderer because they need a PDF Blob for ZIP/merge operations.
      if (id === "overview" && !options.returnBlob) {
        stage.querySelector(".talena-candidate-pdf-cover")?.remove();
        document.body.classList.add("talena-printing-overview");
        try {
          if (document.fonts?.ready) await document.fonts.ready;
          window.print();
        } finally {
          document.body.classList.remove("talena-printing-overview");
        }
        return { printed: true };
      }
      const blob = await window.TalenaPdfExport.exportSections(
        [{node:cover, cover:true}, {node:body, continuous:true}],
        {title:item.label, subject:item.label, returnBlob:true}
      );
      // Package constituent blobs are not standalone exports.
      if (managerReportMetadata && !options.returnBlob) {
        try {
          await window.TalenaManagerReportPdf.recordGenerated(workspace, managerReportMetadata);
        } catch (_auditError) {
          // The PDF blob exists. Do not turn a logging error into a broken export.
          console.warn("Manager report PDF generation audit could not be recorded.");
        }
      }
      if (options.returnBlob) return blob; // #360 consumes the exact same PDF Blob.
      const url = URL.createObjectURL(blob);
      const link = create("a");
      try {
        link.href = url;
        link.download = downloadName;
        document.body.append(link);
        link.click();
        link.remove();
      } finally {
        window.setTimeout(() => URL.revokeObjectURL(url), 30000);
      }
      if (id !== "manager-report") {
        void window.TalenaReportExportActivity?.record?.(
          workspace?.dataset?.reportExportReceiptUrl, id
        );
      }
      return blob;
    } finally {
      stage?.remove();
      exporting = false;
    }
  }
  // #360: brand the merged file with the same existing cover used for every
  // single-report export. No candidate data leaves this page.
  async function exportCover(label) {
    if (!workspace?.isConnected || !window.TalenaPdfExport?.exportSections)
      throw Error(copy.unavailable);
    const title = String(label || "Talena").slice(0, 100);
    const cover = coverFor({label:title});
    const stage = create("div", "process-page candidate-insights-workspace talena-candidate-pdf-stage");
    stage.append(cover);
    document.body.append(stage);
    try {
      await new Promise(resolve => requestAnimationFrame(resolve));
      return await window.TalenaPdfExport.exportSections(
        [{node:cover, cover:true}], {title,subject:title,returnBlob:true}
      );
    } finally {
      stage.remove();
    }
  }
  // Shared icon: native title/ARIA work even before Feather initialises an
  // AJAX-loaded candidate sheet. This is intentionally not a text-sized CTA.
  const pdfIcon = '<svg width="19" height="19" viewBox="0 0 24 24" ' +
    'fill="none" stroke="currentColor" stroke-width="1.75" ' +
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>' +
    '<polyline points="14 2 14 8 20 8"/>' +
    '<path d="M12 12v6m-3-3 3 3 3-3"/></svg>';

  // Every download lives inside the heading/action row, rather than in a
  // standalone top-of-panel row. Keep the native generate button and its
  // listeners intact; only move it into a shared pair with the PDF action.
  const generateSelector = [
    ".js-regenerate-purpose-fit",
    "[data-personality-ai-regenerate]",
    "[data-personality-questions-regenerate]",
    "[data-motivation-ai-regenerate]",
    "[data-motivation-questions-regenerate]",
    "[data-cognitive-interpretation-regenerate]",
    "[data-cognitive-questions-regenerate]",
    "[data-pre-interview-generate][data-regenerate='true']",
    "[data-post-interview-generate][data-regenerate='true']",
    // After interview's individual report cards have their own refresh
    // buttons inside the title toolbar. Pair the PDF export with that
    // existing action instead of inserting a separate row above the card.
    "[data-after-interview-regenerate]",
    // Helhetsbild's structured card has its own refresh action.
    // Pair the existing PDF control with it instead of creating a toolbar row.
    "[data-overall-picture-generate]"
  ].join(", ");

  function findHeading(source) {
    return source.querySelector(
      ".response-styles-header, .team-styles-header, " +
      ".personality-questions-header, .team-report__page-header, " +
      ".communication-styles-report__header, .leadership-report__page-header, .derailment-report__page-header, " +
      ".candidate-insight-page-header, .candidate-reflection__intro"
    );
  }

  function placeToolbar(source, item, toolbar) {
    // Prepare for interview is now the only place for assessment questions.
    // Keep its Refresh and PDF actions adjacent in the main header.
    if (item.id === "combined-interview-questions") {
      const actions = source.querySelector(".pre-interview-question-actions");
      if (actions) {
        actions.append(toolbar);
        toolbar.classList.add("talena-candidate-pdf-toolbar--inline");
        return;
      }
    }
    const generate = source.querySelector(generateSelector);
    const actions = item.id === "overview"
      ? source.querySelector(".ai-overview-header__actions")
      : generate?.parentElement;
    // Overview now reuses existing interpretations and has no Generate action.
    // Keep its PDF control in the existing header action area.
    if (item.id === "overview" && actions && !generate) {
      actions.append(toolbar);
      toolbar.classList.add("talena-candidate-pdf-toolbar--inline", "talena-candidate-pdf-toolbar--overview");
      return;
    }
    if (actions && generate) {
      if (item.id === "overview") {
        toolbar.classList.add("talena-candidate-pdf-toolbar--overview");
      }
      const pair = create("div", "talena-candidate-report-button-pair");
      const parent = generate.parentNode;
      parent.insertBefore(pair, generate);
      pair.append(toolbar, generate);
      generate.classList.add("talena-report-action-button");
      toolbar.classList.add("talena-candidate-pdf-toolbar--inline");
      return;
    }
    // A results-only tab has no Generate control. Reuse its existing
    // heading rather than creating a 42px action row above the heading.
    const header = findHeading(source);
    if (header) {
      header.classList.add("talena-candidate-report-heading-row");
      if (header.classList.contains("team-styles-header") &&
          !header.querySelector(".talena-candidate-report-heading")) {
        // This header has two direct text blocks (h2 + description).
        const heading = create("div", "talena-candidate-report-heading");
        while (header.firstChild) heading.append(header.firstChild);
        header.append(heading);
      }
      header.append(toolbar);
      toolbar.classList.add("talena-candidate-pdf-toolbar--inline");
      return;
    }
    // Some report fragments have no heading or Generate action yet.
    toolbar.classList.add("talena-candidate-pdf-toolbar--standalone");
    source.insertBefore(toolbar, source.firstChild);
  }

  function addToolbar(item) {
    if (item.existingButton || item.packageOnly) return; // No extra toolbar in the Personality subtabs.
    const source = getSource(item);
    if (!source || source.querySelector("[data-candidate-pdf-toolbar]")) return;
    const toolbar = create("div", "talena-candidate-pdf-toolbar");
    toolbar.setAttribute("data-candidate-pdf-toolbar", "");
    const button = create("button",
      "btn btn-icon btn-light talena-candidate-pdf-button talena-report-action-button");
    button.type = "button";
    button.innerHTML = pdfIcon;
    const actionLabel = item.id === "overview" ? copy.overviewAction : copy.action;
    button.setAttribute("aria-label", actionLabel);
    button.title = actionLabel;
    const message = create("span", "talena-candidate-pdf-message");
    message.setAttribute("role", "status");
    message.setAttribute("aria-live", "polite");
    if (item.id === "combined-interview-questions") {
      const menu = create("div", "talena-candidate-download-menu");
      menu.hidden = true;
      menu.setAttribute("role", "menu");
      const options = [
        {format:"pdf", label:copy.pdfChoice, run:() => exportReport(item.id)},
        {format:"word", label:copy.wordChoice, run:() => exportWord(item.id)}
      ];
      options.forEach(option => {
        const choice = create("button", "talena-candidate-download-menu__item", option.label);
        choice.type = "button";
        choice.setAttribute("role", "menuitem");
        choice.dataset.downloadFormat = option.format;
        menu.append(choice);
      });
      button.classList.add("talena-candidate-download-trigger");
      button.setAttribute("aria-haspopup", "menu");
      button.setAttribute("aria-expanded", "false");
      button.setAttribute("aria-label", sv ? "Ladda ner intervjufrågor" : "Download interview questions");
      button.title = button.getAttribute("aria-label");
      toolbar.append(button, menu);
      button.addEventListener("click", event => {
        event.stopPropagation();
        const open = menu.hidden;
        menu.hidden = !open;
        button.setAttribute("aria-expanded", String(open));
      });
      menu.addEventListener("click", async event => {
        const choice = event.target.closest("[data-download-format]");
        if (!choice || button.disabled || exporting) return;
        menu.hidden = true;
        button.setAttribute("aria-expanded", "false");
        button.disabled = true;
        button.setAttribute("aria-busy", "true");
        button.classList.add("is-loading");
        message.textContent = "";
        message.classList.remove("is-error");
        try {
          await options.find(option => option.format === choice.dataset.downloadFormat).run();
          message.textContent = choice.dataset.downloadFormat === "word" ? copy.wordSuccess : copy.success;
        } catch (_) {
          message.textContent = choice.dataset.downloadFormat === "word" ? copy.wordError : copy.error;
          message.classList.add("is-error");
        } finally {
          button.disabled = !isReady(item);
          button.removeAttribute("aria-busy");
          button.classList.remove("is-loading");
        }
      });
      document.addEventListener("click", event => {
        if (!toolbar.contains(event.target)) {
          menu.hidden = true;
          button.setAttribute("aria-expanded", "false");
        }
      });
      button.addEventListener("keydown", event => {
        if (event.key === "Escape") {
          menu.hidden = true;
          button.setAttribute("aria-expanded", "false");
        }
      });
      toolbar.append(message);
      placeToolbar(source, item, toolbar);
      return;
    }
    toolbar.append(button, message);
    placeToolbar(source, item, toolbar);

    button.addEventListener("click", async () => {
      if (button.disabled || exporting) return;
      button.disabled = true;
      button.setAttribute("aria-busy", "true");
      button.classList.add("is-loading");
      message.textContent = "";
      message.classList.remove("is-error");
      try {
        const generated = await exportReport(item.id);
        if (generated != null) message.textContent = item.id === "overview"
          ? copy.overviewSuccess : copy.success;
      } catch (_) {
        message.textContent = copy.error;
        message.classList.add("is-error");
      } finally {
        button.disabled = !isReady(item);
        button.removeAttribute("aria-busy");
        button.classList.remove("is-loading");
      }
    });
  }
  function refresh() {
    queued = false;
    registry.forEach(item => {
      if (item.packageOnly) return;
      addToolbar(item);
      const toolbar = getSource(item)?.querySelector("[data-candidate-pdf-toolbar]");
      if (!toolbar) return;
      const button = toolbar.querySelector("button");
      const status = toolbar.querySelector('[role="status"]');
      const ready = isReady(item);
      if (!exporting) button.disabled = !ready;
      const unavailable = item.outdated?.(getSource(item)) ? copy.outdated : copy.unavailable;
      const actionLabel = item.id === "combined-interview-questions"
        ? (sv ? "Ladda ner intervjufrågor" : "Download interview questions") : copy.action;
      button.title = ready ? actionLabel : unavailable;
      button.setAttribute("aria-label", button.title);
      if (!status) return;
      if (!ready && !status.textContent.trim())
        status.textContent = item.outdated?.(getSource(item)) ? copy.outdated : copy.unavailable;
      if (ready && [copy.unavailable, copy.outdated].includes(status.textContent.trim()))
        status.textContent = "";
    });
  }
  let queued = false;
  const schedule = () => {
    if (queued) return;
    queued = true;
    Promise.resolve().then(refresh);
  };
  function initialize(container = document) {
    const current = container.querySelector?.("[data-candidate-insights-workspace]") ||
      (container.matches?.("[data-candidate-insights-workspace]") ? container : null);
    if (!current) return;
    if (workspace === current) {
      schedule();
      window.TalenaReportPackages?.initialize?.(current);
      return;
    }
    // A different candidate replaces the offcanvas body. Stop observing the
    // previous candidate to prevent stale UI updates and cross-candidate reads.
    observer?.disconnect();
    workspace = current;
    observer = new MutationObserver(schedule);
    observer.observe(workspace, {
      subtree:true, childList:true, characterData:true,
      attributes:true, attributeFilter:["class","hidden","data-has-result","data-status"]
    });
    schedule();
    window.TalenaReportPackages?.initialize?.(current);
  }
  window.TalenaCandidateReports = Object.freeze({
    initialize, getAvailableReports, exportReport, exportCover, getPackageFilename
  });
  initialize(document); // Also supports pages where the sheet is already in the DOM.
})();
