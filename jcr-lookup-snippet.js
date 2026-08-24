// Paste into the DevTools console on a jcr.clarivate.com page while signed in.
// Looks up the JCR abbreviation for each journal and copies the result to your
// clipboard; paste that back to Claude.
(async () => {
  const TITLES = ["Addiction", "Age and Ageing", "Alimentary Pharmacology & Therapeutics", "American Journal of Ophthalmology", "Annals of Internal Medicine", "Annals of the New York Academy of Sciences", "Archives of Medical Science", "Archives of Osteoporosis", "Arthritis & Rheumatology", "Asia-Pacific Journal of Ophthalmology", "BMC Cancer", "BMC Medical Education", "BMJ Mental Health", "BMJ Open", "BMJ Open Diabetes Research & Care", "BMJ Supportive & Palliative Care", "BioDrugs", "Biomedical Journal", "Breast Cancer Research and Treatment", "British Journal of Cancer", "British Journal of Dermatology", "British Journal of Ophthalmology", "CNS Drugs", "Cancers", "Cardiovascular Diabetology", "Clinical Drug Investigation", "Clinical Kidney Journal", "Critical Care", "Critical Care Medicine", "Current Epidemiology Reports", "Current Opinion in Psychiatry", "Diabetes & Metabolism", "Diabetes, Obesity and Metabolism", "Diabetes/Metabolism Research and Reviews", "Drug Safety", "Drug and Alcohol Dependence", "Environmental Toxicology and Pharmacology", "Epidemiology and Health", "Epidemiology and Psychiatric Sciences", "Epilepsia", "European Child & Adolescent Psychiatry", "European Heart Journal", "European Journal of Epidemiology", "Evidence Based Mental Health", "Expert Opinion on Drug Safety", "Frontiers in Cardiovascular Medicine", "Frontiers in Immunology", "Frontiers in Medicine", "Frontiers in Neurology", "Geriatrics & Gerontology International", "Haemophilia", "International Journal of Cancer", "International Journal of Clinical Pharmacy", "International Journal of General Medicine", "International Journal of Geriatric Psychiatry", "International Journal of Stroke", "International Urology and Nephrology", "JAMA Internal Medicine", "JDDG: Journal der Deutschen Dermatologischen Gesellschaft", "Journal of Affective Disorders", "Journal of Hepatocellular Carcinoma", "Journal of Internal Medicine", "Journal of Patient Safety", "Journal of Psychiatric Research", "Journal of Stroke and Cerebrovascular Diseases", "Journal of the American Geriatrics Society", "Journal of the Formosan Medical Association", "Medical Education", "Nature Medicine", "Nephrology Dialysis Transplantation", "Neurology", "Open Heart", "Osteoporosis International", "PLOS ONE", "PLoS ONE", "Pharmacoepidemiology and Drug Safety", "Psychiatry and Clinical Neurosciences", "RMD Open", "Reproductive Sciences", "Schizophrenia Bulletin", "Scientific Reports", "Statistics in Medicine", "The Journal of Dermatology", "The Lancet Neurology", "The Lancet Regional Health - Western Pacific", "Thrombosis and Haemostasis", "eBioMedicine", "eClinicalMedicine"];
  const sid = decodeURIComponent((document.cookie.match(/(?:^|;\s*)PSSID=([^;]+)/) || [])[1] || '');
  if (!sid) { console.error('This tab is not signed in to JCR (no PSSID cookie).'); return; }
  const norm = s => s.toLowerCase().replace(/^the\s+/, '').replace(/[^a-z0-9]+/g, ' ').trim();
  const out = {}, unmatched = [];
  for (let i = 0; i < TITLES.length; i++) {
    const t = TITLES[i];
    try {
      const r = await fetch('/api/jcr3/bwjournal/v1/search-suggestion?query=' + encodeURIComponent(t),
                            { credentials: 'include', headers: { 'X-1P-INC-SID': sid } });
      const js = await r.json();
      const list = (js.data && js.data.journals) || [];
      const exact = list.find(j => norm(j.title || '') === norm(t));
      if (exact) out[t] = exact.journalName;
      else unmatched.push({ title: t, candidates: list.slice(0, 3).map(j => j.journalName + '  ||  ' + j.title) });
    } catch (e) { unmatched.push({ title: t, error: String(e).slice(0, 60) }); }
    if (i % 10 === 0) console.log(i + '/' + TITLES.length);
    await new Promise(r => setTimeout(r, 120));
  }
  console.log('matched ' + Object.keys(out).length + ' of ' + TITLES.length);
  if (unmatched.length) console.log('unmatched:', unmatched);
  copy(JSON.stringify({ matched: out, unmatched }, null, 1));
  console.log('%cCopied to clipboard - paste it back to Claude.', 'font-weight:bold');
})();
