import { ardia, definePlugin, sharedRuntime, type CallContext } from "@ardia/plugin-sdk";

type Fields = Record<string, unknown>;
type Operation = { id: string; action: string; data: Fields };

const queue = new Map<string, Operation>();
const actions = new Set(["add", "edit", "remove", "scan", "import-arc"]);
let lastPoll = -Infinity;
let engines: unknown[] = [];
let companionError: string | null = null;

function object(value: unknown): value is Fields {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function state() {
  const age = Date.now() - lastPoll;
  return { type: "state", connected: age >= 0 && age < 8000, engines, pending: queue.size, error: companionError };
}

function post(message: Fields, view?: string) {
  // Omitting view broadcasts completion and state to all open manager tabs.
  return sharedRuntime().request("page.post", { message, view }).catch(console.error);
}

function requireCli(call: CallContext) {
  if (!object(call.caller) || call.caller.kind !== "cli") {
    throw new Error("Only the local control companion may call these tools.");
  }
}

async function onPageMessage(message: unknown, view: string) {
  if (!object(message)) return;
  const action = message.action;
  if (action === "refresh") {
    try {
      await ardia.storage.set("viewHeartbeat", Date.now());
    } catch {
      return post({ ...state(), error: "Could not signal the automatic companion launcher." }, view);
    }
    return post(state(), view);
  }
  if (typeof action !== "string" || !actions.has(action)) return;
  const reject = (error: string) => post({ type: "result", ok: false, error }, view);
  if (!state().connected) return reject("Shortcut management is connecting. Please try again in a moment.");
  if (queue.size >= 16) return reject("Too many pending changes. Wait and try again.");
  const data = message.data === undefined ? {} : message.data;
  if (!object(data)) return reject("Invalid search details.");
  if ((action === "edit" || action === "remove") && typeof data.id !== "string") {
    return reject("Search ID must be a string.");
  }
  const id = crypto.randomUUID();
  queue.set(id, { id, action, data });
  return post({ type: "queued", id }, view);
}

void definePlugin({
  onPageMessage,
  tools: {
    poll(input: unknown, call) {
      requireCli(call);
      const data = object(input) ? input : {};
      lastPoll = Date.now();
      engines = Array.isArray(data.engines) ? data.engines : [];
      companionError = typeof data.error === "string" ? data.error : null;
      void post(state());
      return { operation: queue.values().next().value ?? null };
    },
    complete(input: unknown, call) {
      requireCli(call);
      if (!object(input) || typeof input.id !== "string" || !queue.delete(input.id)) {
        throw new Error("No matching pending operation.");
      }
      void post({ ...input, type: "result" });
      return { ok: true };
    },
    diagnostics(_input: unknown, call) {
      requireCli(call);
      return { ...state(), operations: Array.from(queue.values()) };
    },
  },
});
