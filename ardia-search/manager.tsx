import { TextInput, Favicon } from "ardia/widgets";
import { isDark } from "ardia/theme";
import { handle } from "./service";

const blank = {name:"", keyword:"", url:""};
const preset = {name:"pub.dev", keyword:"pub", url:"https://pub.dev/packages?q=%s"};

export default function Manager(_props, cx) {
  const [rows, setRows] = cx.useState([]);
  const [snapshot, setSnapshot] = cx.useState({});
  const [query, setQuery] = cx.useState("");
  const [expanded, expand] = cx.useState(false);
  const [domainsOpen, expandDomains] = cx.useState(false);
  const [editor, showEditor] = cx.useState(false);
  const [others, showOthers] = cx.useState(false);
  const [help, showHelp] = cx.useState(false);
  const [form, setForm] = cx.useState(blank);
  const [original, setOriginal] = cx.useState(null);
  const [dialog, setDialog] = cx.useState("");
  const [notice, tell] = cx.useState("");
  const [busy, setBusy] = cx.useState(false);
  const lock = cx.useRef(false);
  const started = cx.useRef(false);
  const dark = isDark();
  const page = dark ? "bg-[#202124]" : "bg-[#f8f9fa]";
  const surface = dark ? "bg-[#292a2d]" : "bg-[#ffffff]";
  const ink = dark ? "text-[#e8eaed]" : "text-[#202124]";
  const muted = dark ? "text-[#bdc1c6]" : "text-[#5f6368]";
  const line = dark ? "border-[#3c4043]" : "border-[#dadce0]";
  const accent = dark ? "text-[#8ab4f8]" : "text-[#1a73e8]";
  const hover = dark ? "bg-[#303134]" : "bg-[#f1f3f4]";
  const rowClass = "flex flex-row items-center shrink-0 gap-3 px-1 py-3 border-b " + line;
  const small = "text-[12px] " + muted;
  const filter = query.trim().toLowerCase();
  const matches = row => [row.name,row.keyword,row.url].join(" ").toLowerCase().includes(filter);
  const managed = rows.filter(row => row.managed);
  const visible = managed.filter(matches);
  const other = rows.filter(row => !row.managed && matches(row));
  const inactive = Object.keys(snapshot.candidates || {}).sort().map(name =>
    ({name, keyword:name.split(".")[0], url:snapshot.candidates[name].url}))
    .filter(row => !rows.some(engine => engine.url === row.url));
  const suggestions = inactive.filter(matches);

  function reset() {
    setOriginal(null); setForm(blank); setDialog(""); tell("");
  }
  async function run(action, data = {}) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true); tell("");
    try {
      const result = await handle(action, data);
      const state = action === "refresh" ? result : await handle("refresh");
      setRows(state.engines);
      if (action === "scan" || action === "refresh") setSnapshot(await handle("snapshot"));
      if (["remove","edit","add"].includes(action)) reset();
      tell(result.message || "");
    } catch (error) { tell(String(error)); }
    finally { lock.current = false; setBusy(false); }
  }
  if (!started.current) { started.current = true; void run("refresh"); }

  function edit(row, mode) {
    reset();
    if (mode === "activate") {
      const base = row.keyword.replace(/[^a-z0-9_-]/gi,"").slice(0,28) || "site";
      let keyword = base, n = 2;
      while (rows.some(r => r.keyword.toLowerCase() === keyword.toLowerCase())) keyword = base + n++;
      setForm({...row, keyword});
    } else { setOriginal(row); setForm(row); }
    setDialog(mode);
  }
  function save() {
    const data = {name:form.name, keyword:form.keyword, url:form.url};
    if (original) void run(dialog === "remove" ? "remove" : "edit", {...data, id:original.id, expected:original});
    else void run("add", data);
  }
  const button = (label, click, inDialog = false) => (
    <div class={"flex items-center justify-center shrink-0 rounded-full border h-8 px-4 text-[12px] cursor-pointer hover:bg-surface-hover " + line + " " + accent}
      onClick={() => { if (!lock.current && (!dialog || inDialog)) click(); }}>{label}</div>
  );
  const field = (key, label, hint = "") => (
    <div key={key} class="flex flex-col flex-1 min-w-0 gap-2">
      <div class={"text-[12px] " + ink}>{label}</div>
      <TextInput value={form[key]} placeholder={preset[key]} onChange={value => setForm(old => ({...old,[key]:value}))} />
      {hint ? <div class={small}>{hint}</div> : null}
    </div>
  );
  const fold = (label, open, toggle) => (
    <div class={"flex flex-row shrink-0 items-center justify-between py-3 px-1 cursor-pointer " + ink} onClick={() => { if (!dialog) toggle(!open); }}>
      <div>{label}</div><div class={muted}>{open ? "⌃" : "⌄"}</div>
    </div>
  );
  const icon = row => {
    const domain = row.url.split("/")[2]?.replace(/^www\./,"");
    const cached = snapshot.icons?.[domain];
    return <Favicon icon={cached ? undefined : "symbol:globe"} favicon={cached} url={row.url} size={16} />;
  };
  const shortcut = row => (
    <div key={row.id} class={rowClass}>
      {icon(row)}
      <div class="flex flex-col flex-1 min-w-0 gap-1">
        <div class="truncate">{row.name}</div>
        <div class={"truncate " + small}>{row.url}</div>
      </div>
      <div class={"w-[120px] truncate " + muted}>{row.keyword}</div>
      {row.managed && row.custom && !row.default ? <div class="flex flex-row gap-[10px]">
        {button("Edit", () => edit(row,"edit"))}
        {button("Remove", () => edit(row,"remove"))}
      </div> : null}
    </div>
  );
  const panel = editor || (filter && other.length > 0);
  const status = busy ? "Working…" : notice;
  return (
    <div class={"relative flex flex-col size-full text-[13px] " + page + " " + ink}>
      <div class={"flex flex-row items-center shrink-0 px-6 h-16 gap-8 border-b " + line}>
        <div class="flex flex-row items-center gap-4 shrink-0">
          <Favicon icon="symbol:gearshape" size={26} />
          <div class="text-[20px] font-semibold">Ardia Search Shortcuts Manager</div>
        </div>
        <div class={"flex flex-row items-center flex-1 min-w-0 max-w-[680px] gap-2 rounded-full px-3 h-10 " + hover}>
          <Favicon icon="symbol:magnifyingglass" size={20} />
          <div class="flex-1 min-w-0"><TextInput value={query} onChange={setQuery} placeholder="Search shortcuts and domains" /></div>
        </div>
      </div>
      <div class="flex flex-col flex-1 min-h-0 items-center overflow-y-scroll">
        <div class={"flex flex-col w-full max-w-[920px] shrink-0 px-6 pt-6 pb-10 " + surface}>
          <div class={"mb-8 " + muted}>Find sites you’ve searched before and manage shortcuts for the address bar.</div>
          {status && !dialog ? <div class={"px-4 py-3 mb-4 rounded " + hover}>{status}</div> : null}
          <div class="flex flex-row items-center gap-[10px] mb-3">
            <div class="font-semibold">Your shortcuts</div><div class={"flex-1 " + small}>{String(managed.length)}</div>
            {button("Import from Arc", () => run("import-arc"))}{button("Refresh", () => run("refresh"))}
          </div>
          {(filter || expanded ? visible : visible.slice(0,5)).map(shortcut)}
          {!visible.length ? <div class={"p-6 " + muted}>{filter ? "No shortcuts match your search." : "Add a search under Manage native shortcuts."}</div> : null}
          {!filter && managed.length > 5 ? fold("Additional shortcuts",expanded,expand) : null}
          <div class="py-6">
            <div class="py-2 cursor-pointer" onClick={() => { if (!dialog) showEditor(!editor); }}>{(panel ? "▼  " : "▶  ") + "Manage native shortcuts"}</div>
          </div>
          {panel ? <div class="flex flex-col gap-4 mb-6">
            <div class="font-semibold">Add a search</div>
            <div class="flex flex-row">{button("Use pub.dev example", () => setForm(preset))}</div>
            <div class="flex flex-row gap-5">{field("name","Site name")}{field("keyword","Shorthand")}</div>
            {field("url","Search URL","Use %s or {query} where the search terms go.")}
            <div class={small}>{(form.keyword || "pub") + " + Space → kaisel → " + (form.url || "Enter").replace("%s","kaisel")}</div>
            <div class="flex flex-row">{button("Add search", save)}</div>
            <div class="py-2 cursor-pointer" onClick={() => { if (!dialog) showOthers(!others); }}>{(others || filter ? "▼  " : "▶  ") + "Other native search engines (" + other.length + ")"}</div>
            {others || filter ? other.map(shortcut) : null}
          </div> : null}
          <div class="flex flex-row items-center gap-3 mb-3">
            <div class="flex flex-col gap-1 flex-1">
              <div class="flex flex-row items-center gap-3"><div class="font-semibold">Inactive shortcuts</div><div class={small}>{String(inactive.length)}</div></div>
              <div class={muted}>Search shortcuts found in your history that haven’t been added to Ardia.</div>
            </div>
            {button("Scan history", () => run("scan"))}
          </div>
          <div class={small}>{snapshot.scanned != null ? inactive.length + " inactive shortcuts · Scanned " + snapshot.scanned + " history entries" : "No history snapshot yet. Select Scan history to discover search shortcuts."}</div>
          <div class={rowClass + " mt-5 " + small}><div class="w-[30%]">Domain</div><div>Query URL</div></div>
          {(filter || domainsOpen ? suggestions : suggestions.slice(0,5)).map(row =>
            <div key={row.name} class={rowClass}>
              <div class="flex flex-row items-center gap-3 w-[30%]">{icon(row)}<div class="truncate">{row.name}</div></div>
              <div class={"flex-1 min-w-0 truncate " + muted}>{row.url}</div>
              {button("Activate", () => edit(row,"activate"))}
            </div>)}
          {!filter && suggestions.length > 5 ? fold("Additional inactive sites",domainsOpen,expandDomains) : null}
          <div class={"py-5 cursor-pointer text-[12px] " + accent} onClick={() => { if (!dialog) showHelp(!help); }}>{(help ? "▼  " : "▶  ") + "About history discovery"}</div>
          {help ? <div class={small}>Scan history checks up to 20,000 entries locally and removes the search terms from suggestions.</div> : null}
          <div class={"mt-5 pt-4 border-t " + line + " " + small}>Domains are inferred from search-like URLs in history. A match is a candidate, not confirmation that a site supports reusable search shortcuts.</div>
        </div>
      </div>
      {dialog ? <div class="absolute inset-0 flex items-center justify-center bg-[rgba(0,0,0,0.4)]">
        <div class={"flex flex-col w-[520px] max-w-full rounded-lg shadow-xl p-6 gap-5 " + surface}>
          <div class="text-[16px] font-semibold mb-3">{dialog === "remove" ? "Remove this search?" : dialog === "edit" ? "Edit search" : "Activate site search"}</div>
          {dialog === "remove" ? <div>{form.name + " (" + form.keyword + ") will stop working in Ardia."}</div> :
            <div class="flex flex-col gap-5">
              {field("name","Site name")}
              {field("keyword","Shorthand","Type this in the address bar, followed by Space or Tab.")}
              {field("url","Query URL",(dialog === "activate" ? "Inferred from history. Review the URL. " : "") + "%s is replaced by your search terms.")}
            </div>}
          {status ? <div class={small}>{status}</div> : null}
          <div class="flex flex-row justify-end gap-[10px] mt-5">
            {button(dialog === "remove" ? "Keep search" : "Cancel",reset,true)}
            {button(dialog === "remove" ? "Remove search" : dialog === "edit" ? "Save changes" : "Activate",save,true)}
          </div>
        </div>
      </div> : null}
    </div>
  );
}
