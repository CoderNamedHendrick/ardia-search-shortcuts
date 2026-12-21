const keys = /^(q|query|search|search_query|searchquery|searchterm|search_term|searchtext|keywords|keyword|term|text|s)$/i;
const publicPart = /^(search|searches|results|packages|s|filter|find|catalogsearch|result|search\.php|index\.php|search\.html|web|images|news|videos|shop|proxy|en|en-us|en-gb)$/i;

export function candidate(address) {
  // QuickJS does not require a DOM URL implementation. Accept only public paths.
  const match = /^(https?):\/\/([a-z0-9.-]+)(?::([0-9]+))?(\/[^?#]*)?(?:\?([^#]*))?(?:#.*)?$/i.exec(address);
  if (!match) return;
  const [, scheme, host, port, path = "/", query = ""] = match;
  if (port && port !== (scheme === "https" ? "443" : "80")) return;
  const parts = path.split("/").filter(Boolean);
  const terms = query.split("&").filter(pair => {
    const [key, value] = pair.split("=");
    return keys.test(key) && value && !/^(true|false|0|1|null|undefined|[+]+)$/i.test(value);
  });
  let tail;
  if (terms.length === 1 && parts.every(part => publicPart.test(part))) {
    tail = path + "?" + terms[0].split("=")[0] + "=%s";
  } else if (!terms.length && parts.length >= 2 && /^search(es)?$/i.test(parts[parts.length-2])
             && parts.slice(0,-1).every(part => publicPart.test(part))) {
    tail = "/" + parts.slice(0,-1).join("/") + "/%s";
  } else return;
  const name = host.toLowerCase().replace(/^www\./, "");
  return {name, keyword: name.split(".")[0], url: scheme + "://" + host + tail};
}

export async function discover(call, stats = {}) {
  const counts = new Map(), best = new Map(), until = Date.now();
  let offset = 0;
  stats.scanned = 0;
  stats.complete = false;
  for (let i = 0; i < 20; i++) {
    const page = await call("history.search", {until, offset, limit: 1000});
    stats.scanned += page.items.length;
    stats.complete = page.nextOffset == null && !page.truncated;
    for (const item of page.items) {
      if (item.clipped) continue;
      const row = candidate(item.url);
      if (!row) continue;
      const n = (counts.get(row.url) || 0) + 1;
      counts.set(row.url, n);
      const previous = best.get(row.name);
      if (!previous || n > counts.get(previous.url)) best.set(row.name, row);
    }
    if (!page.items.length || !(page.nextOffset > offset)) break;
    offset = page.nextOffset;
  }
  return Array.from(best.values()).sort((a,b) => a.name.localeCompare(b.name));
}

export function fields(input) {
  const name = input.name.trim(), keyword = input.keyword.trim();
  const url = input.url.trim().replace("{query}", "%s");
  if (!name || name.length > 60 || /[\x00-\x1f]/.test(name)) throw Error("Enter a site name of up to 60 characters.");
  if (!/^@?[a-z0-9][a-z0-9_.-]{0,31}$/i.test(keyword)) throw Error("Use a short keyword without spaces.");
  if (!/^https?:\/\/[a-z0-9.-]+(:[0-9]+)?[/?#]/i.test(url) || /[\s\\\x00-\x1f]/.test(url)
      || url.split("%s").length !== 2 || url.length > 2000) throw Error("Use an HTTP(S) search URL containing one %s.");
  return {name, keyword, url};
}

export function signature({name, keyword, url}) { return {name, keyword, url}; }

export async function change(call, owned, action, input, expected) {
  const rows = await call("search.engines", {});
  const value = action === "remove" ? null : fields(input);
  const id = expected?.id;
  if (action !== "add") {
    const row = rows.find(item => item.id === id);
    if (!row?.custom || row.default || !Object.prototype.hasOwnProperty.call(owned, id))
      throw Error("Only manager-owned, non-default shortcuts can be changed.");
    if (JSON.stringify(signature(row)) !== JSON.stringify(signature(expected)))
      throw Error("Shortcut changed in Ardia. Refresh and try again.");
  }
  if (value && rows.some(row => row.id !== id && row.keyword.toLowerCase() === value.keyword.toLowerCase()))
    throw Error("This keyword already exists.");
  if (action === "add") {
    const added = await call("search.add", value);
    owned[added.id] = signature(added);
  } else if (action === "edit") {
    await call("search.update", {id, ...value});
    owned[id] = value;
  } else if (action === "remove") {
    await call("search.remove", {id});
    delete owned[id];
  } else throw Error("Unsupported operation.");
}
