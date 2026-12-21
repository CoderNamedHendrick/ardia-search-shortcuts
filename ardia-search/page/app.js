/* Domain snapshots load from the plugin's own files. No network or remote scripts. */
const form = document.querySelector('#search-form');
const notice = document.querySelector('#notice');
let state = {connected: false, engines: [], pending: 0};
let editing = null, removing = null, busy = false, renderedEngines = null;
let activationCandidate = null;
let scanSummary = null;
let siteIcons = {};
const $ = (id) => document.getElementById(id);
function tell(message, error = false) { notice.textContent = message; notice.className = error ? 'error' : ''; }
function send(action, data = {}) {
  if (!window.ardia) { tell('Open this page through the Search Shortcuts plugin in Ardia.', true); return; }
  window.ardia.send({action, data});
}
function controls() {
  $('import-arc').disabled = !state.connected || busy || state.pending > 0;
  $('reload-domains').disabled = !state.connected || busy || state.pending > 0;
  document.querySelectorAll('[data-template]').forEach(button => {
    const added = state.engines.some(engine => engine.url === button.dataset.template);
    button.dataset.protected = String(added);
    button.textContent = added ? 'Added' : 'Activate';
    button.setAttribute('aria-label', `${added ? 'Already configured' : 'Activate'} ${button.dataset.domain}`);
    button.title = added ? 'This query URL is already configured in Ardia.' : (!state.connected ? 'Connecting to shortcut management…' : 'Choose a shorthand for this site');
  });
  $('save').disabled = !state.connected || busy || state.pending > 0;
  document.querySelectorAll('[data-mutation]').forEach(b => b.disabled = b.dataset.protected === 'true' || !state.connected || busy || state.pending > 0);
  $('connection').textContent = state.connected ? (state.pending ? 'Applying change…' : 'Management connected') : 'History snapshot';
  $('connection').className = 'status' + (state.connected ? ' online' : '');
  $('setup').hidden = state.connected;
}
function reset() {
  editing = null; form.reset(); $('form-title').textContent = 'Add a search';
  $('save').textContent = 'Add search'; $('cancel').hidden = true; preview();
}
function preview() {
  const keyword = form.elements.keyword.value || 'pub';
  const url = form.elements.url.value.replace('{query}', '%s');
  $('preview').textContent = url.includes('%s') ? `${keyword} + Space → kaisel → ${url.replace('%s', 'kaisel')}` : `Example: ${keyword} + Space → kaisel → Enter`;
}
function siteIcon(domain) {
  const icon = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  icon.setAttribute('viewBox', '0 0 24 24'); icon.setAttribute('aria-hidden', 'true');
  const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
  circle.setAttribute('cx', '12'); circle.setAttribute('cy', '12'); circle.setAttribute('r', '9');
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', 'M3 12h18M12 3c-5 5-5 13 0 18M12 3c5 5 5 13 0 18');
  icon.append(circle, path);
  if (domain && (siteIcons[domain] === `icons/${domain}.png` ||
      (window.ardia?.snapshot && siteIcons[domain]?.startsWith('data:image/png;base64,')))) {
    const image = document.createElement('img');
    image.src = siteIcons[domain]; image.alt = ''; image.width = 16; image.height = 16;
    image.addEventListener('error', () => image.replaceWith(icon), {once: true});
    return image;
  }
  return icon;
}
function row(engine, editable) {
  const container = document.createElement('div'); container.className = 'row';
  container.dataset.search = [engine.name, engine.keyword, engine.url].join(' ').toLowerCase();
  const site = document.createElement('div'); site.className = 'site';
  const name = document.createElement('strong'); name.textContent = engine.name;
  const url = document.createElement('small'); url.textContent = engine.url;
  const details = document.createElement('div'); details.className = 'site-details'; details.append(name, url);
  let domain = '';
  try { domain = new URL(engine.url).hostname.replace(/^www\./, ''); } catch {}
  site.append(siteIcon(domain), details);
  const chip = document.createElement('span'); chip.className = 'chip'; chip.textContent = engine.keyword;
  container.append(site, chip);
  if (editable) {
    const actions = document.createElement('div'); actions.className = 'actions';
    for (const label of ['Edit', 'Remove']) {
      const button = document.createElement('button'); button.type = 'button'; button.className = 'secondary'; button.textContent = label; button.dataset.mutation = '';
      button.disabled = Boolean(engine.default);
      button.dataset.protected = String(Boolean(engine.default));
      if (engine.default) button.title = 'This is now your default engine. Manage it in Ardia Settings.';
      button.onclick = () => {
        if (label === 'Edit') {
          $('manager').open = true;
          editing = engine;
          for (const field of ['name', 'keyword', 'url']) form.elements[field].value = engine[field];
          $('form-title').textContent = 'Edit search'; $('save').textContent = 'Save changes'; $('cancel').hidden = false;
          preview(); form.elements.name.focus(); form.scrollIntoView({behavior: 'smooth', block: 'center'});
        } else { removing = engine; $('remove-name').textContent = `${engine.name} (${engine.keyword})`; $('remove-dialog').showModal(); }
      };
      actions.append(button);
    }
    container.append(actions);
  }
  return container;
}
function render() {
  const snapshot = JSON.stringify([state.engines, siteIcons]);
  if (snapshot === renderedEngines) { controls(); return; }
  renderedEngines = snapshot;
  const managed = state.engines.filter(e => e.managed), other = state.engines.filter(e => !e.managed);
  $('count').textContent = managed.length; $('other-count').textContent = `(${other.length})`;
  $('searches').replaceChildren(...managed.map(e => row(e, true)));
  if (!managed.length) { const p = document.createElement('p'); p.className = 'empty'; p.textContent = 'No shortcuts added here yet. Add your first search above.'; $('searches').append(p); }
  $('other-searches').replaceChildren(...other.map(e => row(e, false)));
  filterAll();
  controls();
}
form.addEventListener('input', preview);
form.addEventListener('submit', event => {
  event.preventDefault(); if (busy || !state.connected || state.pending) return;
  const data = Object.fromEntries(new FormData(form));
  if (editing) { data.id = editing.id; data.expected = {name: editing.name, keyword: editing.keyword, url: editing.url}; }
  busy = true; controls(); tell('Applying change in Ardia…'); send(editing ? 'edit' : 'add', data);
});
$('preset').onclick = () => { reset(); form.elements.name.value = 'pub.dev'; form.elements.keyword.value = 'pub'; form.elements.url.value = 'https://pub.dev/packages?q=%s'; preview(); };
$('cancel').onclick = reset;
$('refresh').onclick = () => send('refresh');
$('import-arc').onclick = () => {
  if (!state.connected || busy || state.pending) return;
  busy = true; controls(); tell('Importing Arc shortcuts…'); send('import-arc');
};
$('cancel-remove').onclick = () => { removing = null; $('remove-dialog').close(); };
$('confirm-remove').onclick = () => {
  if (!removing || busy || !state.connected || state.pending) return;
  const {id, name, keyword, url} = removing;
  busy = true; controls(); send('remove', {id, expected: {name, keyword, url}}); $('remove-dialog').close(); removing = null;
};
if (window.ardia) {
  window.ardia.addEventListener('message', event => {
    const data = event.data;
    if (data.type === 'state') { state = data; render(); if (data.error) tell(data.error, true); }
    if (data.type === 'queued') { busy = true; tell('Applying change in Ardia…'); controls(); }
    if (data.type === 'result') {
      busy = false; state.pending = 0;
      tell(data.ok ? data.message : data.error, !data.ok);
      if (activationCandidate) {
        if (data.ok) { $('activate-dialog').close(); activationCandidate = null; }
        else { $('activation-error').textContent = data.error; $('activation-error').hidden = false; }
      }
      if (data.ok && !data.refreshDomains && !data.importedArc) reset();
      if (data.refreshDomains) loadDomains();
      controls(); send('refresh');
    }
  });
  send('refresh');
  setInterval(() => { if (document.visibilityState === 'visible') send('refresh'); }, 3000);
} else { $('setup').hidden = false; tell('Open Manage Search Shortcuts from Ardia’s command bar after enabling the plugin.', true); }

function usableQuery(domain, template) {
  try {
    const parsed = new URL(template);
    return /^https?:$/.test(parsed.protocol) && !parsed.username && !parsed.password &&
      parsed.hostname.replace(/^www\./, '') === domain && template.split('%s').length === 2;
  } catch { return false; }
}

async function loadDomains() {
  $('reload-domains').disabled = true;
  try {
    let snapshot;
    if (window.ardia?.snapshot) {
      snapshot = await window.ardia.snapshot();
    } else {
      const response = await fetch('history-domains.json', {cache: 'no-store'});
      if (!response.ok) throw new Error('No snapshot');
      snapshot = await response.json();
    }
    if (!Array.isArray(snapshot.domains) || !snapshot.domains.every(d => typeof d === 'string' && /^[a-z0-9.-]+$/i.test(d))) throw new Error('Invalid snapshot');
    siteIcons = snapshot.icons || {};
    const domains = [...new Set(snapshot.domains)].filter(domain => usableQuery(domain, snapshot.candidates?.[domain]?.url)).sort();
    $('domains').replaceChildren(...domains.map(domain => {
      const item = document.createElement('tr'); item.className = 'domain'; item.dataset.domain = domain;
      const cell = document.createElement('td');
      const name = document.createElement('span'); name.textContent = domain;
      cell.append(siteIcon(domain), name);
      const queryCell = document.createElement('td'); queryCell.className = 'query-url';
      const actionCell = document.createElement('td'); actionCell.className = 'activate-cell';
      const template = snapshot.candidates?.[domain]?.url;
      queryCell.textContent = template; queryCell.title = template;
      item.dataset.search = `${domain} ${template}`.toLowerCase();
      const activate = document.createElement('button'); activate.type = 'button'; activate.textContent = 'Activate';
      activate.dataset.mutation = ''; activate.dataset.template = template; activate.dataset.domain = domain;
      activate.setAttribute('aria-label', `Activate ${domain}`);
      activate.onclick = () => {
        activationCandidate = {domain, url: template};
        const activationForm = $('activate-form');
        activationForm.elements.name.value = domain;
        let keyword = domain.replace(/^www\./, '').split('.')[0].replace(/[^A-Za-z0-9_-]/g, '').slice(0, 28) || 'site';
        const base = keyword;
        let suffix = 2;
        while (state.engines.some(e => e.keyword.toLowerCase() === keyword.toLowerCase())) keyword = base + suffix++;
        activationForm.elements.keyword.value = keyword;
        activationForm.elements.url.value = template;
        $('activation-error').hidden = true;
        $('activate-dialog').showModal(); activationForm.elements.keyword.focus();
      };
      actionCell.append(activate);
      item.append(cell, queryCell, actionCell); return item;
    }));
    const date = new Date(snapshot.generatedAt);
    scanSummary = `Scanned ${Number(snapshot.scanned) || 0} history entries${Number.isNaN(date.getTime()) ? '' : ' · ' + date.toLocaleString()}${snapshot.complete ? '' : ' · Partial scan'}`;
    filterAll();
    render();
  } catch {
    scanSummary = null;
    $('scan-status').textContent = 'No history snapshot yet. Select Scan history to discover search shortcuts.';
    $('domain-count').textContent = '0'; $('domains').replaceChildren();
  } finally { controls(); }
}
let wasSearching = false, managerWasOpen = false, otherWasOpen = false, domainsExpanded = false, shortcutsExpanded = false;
function filterAll() {
  const query = $('filter-domains').value.trim().toLowerCase();
  let visible = 0, inactiveCount = 0, eligibleIndex = 0;
  for (const row of $('domains').children) {
    const template = row.querySelector('[data-template]')?.dataset.template;
    const added = state.engines.some(engine => engine.url === template);
    if (!added) inactiveCount++;
    const matches = (row.dataset.search || row.dataset.domain).includes(query);
    row.hidden = added || !matches || (!query && !domainsExpanded && eligibleIndex >= 5);
    if (!added && matches) eligibleIndex++;
    if (!row.hidden) visible++;
  }
  $('domain-count').textContent = inactiveCount;
  if (scanSummary) $('scan-status').textContent = `${inactiveCount} inactive shortcuts · ${scanSummary}`;
  $('toggle-domains').hidden = Boolean(query) || inactiveCount <= 5;
  $('toggle-domains').setAttribute('aria-expanded', String(domainsExpanded));
  $('filter-empty').textContent = query ? 'No inactive shortcuts match your search.' : 'No inactive shortcuts available.';
  $('filter-empty').hidden = visible > 0 || (!query && !scanSummary);
  let shortcutMatches = 0, otherMatches = 0;
  for (const row of document.querySelectorAll('#searches .row, #other-searches .row')) {
    const managed = row.parentElement.id === 'searches';
    const matches = row.dataset.search.includes(query);
    row.hidden = !matches || (managed && !query && !shortcutsExpanded && shortcutMatches >= 5);
    if (matches && managed) shortcutMatches++;
    if (matches && !managed) otherMatches++;
  }
  $('toggle-shortcuts').hidden = Boolean(query) || shortcutMatches <= 5;
  $('toggle-shortcuts').setAttribute('aria-expanded', String(shortcutsExpanded));
  $('shortcuts-filter-empty').hidden = !query || shortcutMatches > 0 || !document.querySelector('#searches .row');
  const other = $('other-searches').closest('details');
  if (query) {
    if (!wasSearching) { managerWasOpen = $('manager').open; otherWasOpen = other.open; }
    if (otherMatches) $('manager').open = true;
    if (otherMatches) other.open = true;
  } else if (wasSearching) {
    $('manager').open = managerWasOpen;
    other.open = otherWasOpen;
  }
  wasSearching = Boolean(query);
}
$('filter-domains').addEventListener('input', filterAll);
$('toggle-domains').onclick = () => { domainsExpanded = !domainsExpanded; filterAll(); };
$('toggle-shortcuts').onclick = () => { shortcutsExpanded = !shortcutsExpanded; filterAll(); };
$('reload-domains').onclick = () => {
  if (!state.connected || busy || state.pending) return;
  busy = true; controls(); tell('Scanning browser history…'); send('scan');
};
$('cancel-activation').onclick = () => { $('activate-dialog').close(); activationCandidate = null; };
$('activate-dialog').addEventListener('cancel', () => { activationCandidate = null; });
$('activate-form').addEventListener('submit', event => {
  event.preventDefault();
  if (!activationCandidate || !state.connected || busy || state.pending) return;
  busy = true; controls(); $('activation-error').hidden = true;
  send('add', Object.fromEntries(new FormData($('activate-form'))));
});
loadDomains();
