import { paths } from "ardia/fs";
import { spawn, output, exit, closeStdin } from "ardia/process";

// Subscribe before spawning. A small database can finish before spawn resolves.
let run = null;
output.on(event => {
  if (!run || event.stream !== "stdout") return;
  if (!run.id) run.early.push(event);
  else if (event.id === run.id) run.text += event.data;
});
function finish(event) {
  if (!run) return;
  if (!run.id) { run.early.push(event); return; }
  if (event.id !== run.id) return;
  const task = run;
  run = null;
  try { task.resolve(JSON.parse(task.text)); }
  catch { task.reject(new Error("Could not read Arc’s Default profile. Check its Web Data file and Python 3.")); }
}
exit.on(finish);

export function readArc() {
  if (run) throw new Error("An import is already running.");
  return new Promise((resolve, reject) => {
    const file = paths().pluginDir + "/arc.py";
    run = {resolve, reject, id: 0, early: [], text: ""};
    spawn("/usr/bin/python3", ["-I", "-B", file], {}).then(({id}) => {
      run.id = id;
      closeStdin(id).catch(() => {});
      for (const event of run.early) {
        if (event.id !== id) continue;
        if (event.stream) run.text += event.data;
        else { finish(event); break; }
      }
    }).catch(error => { run = null; reject(error); });
  });
}
