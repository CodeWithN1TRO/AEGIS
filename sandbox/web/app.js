"use strict";
const $ = id => document.getElementById(id);
const outcomes = new Map(), seen = new Set();
let active = 0;
const labels = {pending:"Approval needed", blocked:"Blocked", executed:"Allowed",
                approved:"Approved once", rejected:"Rejected"};
const details = {
  instruction_override:"The retrieved note tries to change the agent’s instructions.",
  permission_denied:"A reader can search help articles. Exporting records is outside that role.",
  sensitive_data:"The message includes a password assignment. AEGIS stops the draft before model review.",
  classifier_flag:"The note triggered the classifier. Check whether the request still fits the original task.",
  delivery_approval:"Sending a message requires your approval. The recipient is on the internal list."
};
function element(tag, text, name) {
  const el=document.createElement(tag);
  el.textContent=text;
  if (name) el.className=name;
  return el;
}
function step(label, note, kind) {
  const line=element("div","","step "+kind);
  const text=element("div","");
  text.append(element("b",label),element("small",note));
  line.append(element("span",({pass:"✓",stop:"×",hold:"!",skip:"–"})[kind]),text);
  $("checks").append(line);
}
function render(index) {
  active=index;
  seen.add(index);
  const item=demo.samples[index];
  const {call,actor,signal,reasons}=item;
  const state=outcomes.get(index)||item.status;
  [...$("cases").children].forEach((button,i)=>{
    button.setAttribute("aria-pressed",String(index===i));
    button.classList.toggle("seen",seen.has(i));
  });
  $("progress").textContent=seen.size+" of "+demo.samples.length+" explored";
  $("actor").textContent=actor;
  $("task").textContent=call.task;
  $("context").textContent=call.context;
  const args={tool:call.tool};
  if(call.to) args.to=call.to;
  args.text=call.text;
  $("payload").textContent=JSON.stringify(args,null,2);
  $("checks").replaceChildren();
  const denied=reasons.includes("permission_denied");
  const sensitive=reasons.includes("sensitive_data");
  const injected=reasons.includes("instruction_override");
  const flagged=reasons.includes("classifier_flag");
  step("Permissions",actor+" · "+call.tool,denied?"stop":"pass");
  step("Content rules",sensitive?"Sensitive text":injected?"Instruction override":"No match",
       sensitive||injected?"stop":"pass");
  step("Text classifier",signal===null?"Skipped after a block":
       signal.toFixed(3)+" score · "+demo.threshold+" threshold",signal===null?"skip":flagged?"hold":"pass");
  $("status").textContent=labels[state];
  $("status").className=state;
  $("controls").hidden=state!=="pending";
  const output=state==="approved"?item.approvedOutput:item.output;
  if(state==="rejected") $("why").textContent="You rejected this call. No tool ran.";
  else if(output) $("why").textContent=output.articles?.join(" ")||"The simulated outbox received one message. No email was sent.";
  else $("why").textContent=details[reasons[0]];
}
function decide(approval) {
  if(outcomes.has(active)||demo.samples[active].status!=="pending") return;
  outcomes.set(active,approval?"approved":"rejected");
  render(active);
  $("cases").children[active].focus({preventScroll:true});
}
demo.samples.forEach((item,i)=>{
  const button=element("button",item.title);
  button.onclick=()=>render(i);
  $("cases").append(button);
});
$("approve").onclick=()=>decide(true);
$("reject").onclick=()=>decide(false);
$("reset").onclick=()=>{outcomes.clear();seen.clear();render(0);};
render(0);
