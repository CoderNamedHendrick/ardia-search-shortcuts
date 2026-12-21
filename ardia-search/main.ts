import { command } from "ardia/chrome";
import { open } from "ardia/tabs";

command.on(({command: id}) => {
  if (id === "ardia-search.manage") open("ardia://plugin/ardia-search/manage");
});
