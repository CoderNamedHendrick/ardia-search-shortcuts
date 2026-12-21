import { call } from "ardia/browser";
import { get, set } from "ardia/storage";
import { exists, readText } from "ardia/fs";
import { readArc } from "./arc";
import { change, discover, fields } from "./model";

const legacy = "~/Library/Application Support/ArdiaSearchCompanion/";
async function ownership() {
  let owned = await get("managed");
  if (owned == null) {
    owned = await exists(legacy + "state.json") ? JSON.parse(await readText(legacy + "state.json")).managed : {};
    if (!owned || typeof owned !== "object" || Array.isArray(owned)) throw Error("Invalid previous ownership file.");
    await set("managed", owned);
  }
  return owned;
}

async function scan() {
  const stats = {generatedAt: Date.now()};
  const items = await discover(call, stats);
  const candidates = {}, icons = {};
  let budget = 400000;
  for (const {name, url} of items) {
    candidates[name] = {url};
    if (budget <= 0) continue;
    try {
      const icon = await call("favicons.get", {url: "https://" + name + "/"});
      if (icon.found && icon.mime === "image/png" && icon.data.length <= budget) {
        icons[name] = "data:image/png;base64," + icon.data;
        budget -= icon.data.length;
      }
    } catch { /* The page provides a globe when a cached icon isn't available. */ }
  }
  await set("snapshot", {...stats, domains: Object.keys(candidates), candidates, icons});
  return {refreshDomains: true, message: "History scan complete."};
}

export async function handle(action, data = {}) {
  if (action === "snapshot") {
    const snapshot = await get("snapshot");
    if (snapshot) return snapshot;
    for (const path of [legacy + "page/history-domains.json", legacy + "legacy-snapshot.json"]) {
      if (await exists(path)) {
        let previous;
        try { previous = JSON.parse(await readText(path)); }
        catch { continue; }
        if (previous?.candidates) {
          previous.icons = {};
          await set("snapshot", previous);
          return previous;
        }
      }
    }
    return {};
  }
  const owned = await ownership();
  if (action === "refresh") {
    const rows = await call("search.engines", {});
    const engines = rows.map(row => ({...row, managed: Object.prototype.hasOwnProperty.call(owned, row.id)}));
    return {type: "state", connected: true, pending: 0, engines};
  }
  const result = {type:"result", ok:true};
  if (action === "scan") return {...result, ...await scan()};
  if (action === "import-arc") {
    const items = await readArc();
    const rows = await call("search.engines", {});
    const keywords = new Set(rows.map(row => row.keyword.toLowerCase()));
    let added = 0;
    for (const item of items) {
      try { fields(item); } catch { continue; }
      if (keywords.has(item.keyword.toLowerCase())) continue;
      await change(call, owned, "add", item, null);
      await set("managed", owned);
      keywords.add(item.keyword.toLowerCase());
      added++;
    }
    return {...result, importedArc:true, message:"Imported " + added + " shortcuts. Skipped " + (items.length - added) + " duplicate or unsupported entries."};
  }
  if (!["add", "edit", "remove"].includes(action)) throw Error("Unknown operation.");
  await change(call, owned, action, data, data.id ? {...data.expected, id:data.id} : null);
  await set("managed", owned);
  return {...result, message: action === "remove" ? "Shortcut removed." : "Shortcut saved in Ardia."};
}
