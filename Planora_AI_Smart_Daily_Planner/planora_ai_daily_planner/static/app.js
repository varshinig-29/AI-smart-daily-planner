const $ = (id) => document.getElementById(id);
let tasks = [];
let currentFilter = "all";

function localDateString() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
}
function prettyDate(value) {
  const d = new Date(value + "T00:00:00");
  return d.toLocaleDateString(undefined,{month:"short",day:"numeric"});
}
function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
function toast(message) {
  $("toast").textContent = message;
  $("toast").classList.add("show");
  setTimeout(() => $("toast").classList.remove("show"), 2300);
}
async function api(url, options={}) {
  const response = await fetch(url,{headers:{"Content-Type":"application/json"},...options});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Something went wrong.");
  return data;
}
async function loadTasks() {
  try {
    tasks = await api("/api/tasks");
    renderTasks();
    await loadInsights();
  } catch (error) {
    toast(error.message);
  }
}
function renderTasks() {
  const list = $("taskList");
  let visible = tasks.filter(t => currentFilter==="all" || (currentFilter==="pending" && !t.completed) || (currentFilter==="completed" && t.completed));
  if (!visible.length) {
    list.innerHTML = `<div class="empty-state"><div class="empty-illustration">✦</div><strong>${currentFilter==="completed"?"No completed tasks yet":"Your day starts here"}</strong><p>${currentFilter==="completed"?"Finish a task and it will appear here.":"Add your first task and build a plan that works for you."}</p></div>`;
    return;
  }
  list.innerHTML = visible.map(t => `
    <div class="task-item ${t.completed?"is-done":""}">
      <button class="check-btn ${t.completed?"checked":""}" data-toggle="${t.id}" aria-label="Mark task complete">${t.completed?"✓":""}</button>
      <div class="task-info"><div class="task-title">${escapeHTML(t.title)}</div>
        <div class="task-meta"><span class="category-tag">${escapeHTML(t.category)}</span><span class="priority ${t.priority}">${t.priority}</span></div>
      </div>
      <span class="task-date">${prettyDate(t.due_date)} · ${t.due_time}</span>
      <button class="delete-btn" data-delete="${t.id}" aria-label="Delete task">×</button>
    </div>`).join("");
}
async function loadInsights() {
  const data = await api("/api/insights");
  $("totalCount").textContent = data.total;
  $("completedCount").textContent = data.completed;
  $("todayCount").textContent = data.today;
  $("rateCount").textContent = data.completion_rate;
  $("rateBar").style.width = data.completion_rate + "%";
  $("snapshotDone").textContent = `${data.completed} task${data.completed===1?"":"s"} completed`;
  $("snapshotPending").textContent = `${data.pending} task${data.pending===1?"":"s"} remaining`;
  $("suggestions").innerHTML = data.suggestions.map(s=>`<li>${escapeHTML(s)}</li>`).join("");
  if (data.next_task) {
    $("nextFocus").innerHTML = `<span class="next-label">NEXT BEST FOCUS</span><strong>${escapeHTML(data.next_task.title)}</strong><small>${data.next_task.priority} priority · Due ${prettyDate(data.next_task.due_date)}</small>`;
  } else {
    $("nextFocus").innerHTML = `<span class="next-label">NEXT BEST FOCUS</span><strong>All caught up!</strong><small>Add a task whenever you're ready.</small>`;
  }
}
function openModal() {
  $("taskModal").classList.add("show");
  $("taskTitle").focus();
}
function closeModal() {
  $("taskModal").classList.remove("show");
  $("taskForm").reset();
  $("taskDate").value = localDateString();
  $("taskTime").value = "17:00";
  $("formError").textContent = "";
}
$("openModal").addEventListener("click",openModal);
$("closeModal").addEventListener("click",closeModal);
$("taskModal").addEventListener("click",e=>{if(e.target===$("taskModal"))closeModal();});
document.addEventListener("keydown",e=>{if(e.key==="Escape")closeModal();});
$("taskForm").addEventListener("submit",async e=>{
  e.preventDefault();
  $("formError").textContent = "";
  const payload = {
    title:$("taskTitle").value.trim(), category:$("taskCategory").value,
    priority:$("taskPriority").value, due_date:$("taskDate").value,
    due_time:$("taskTime").value || "17:00"
  };
  try {
    await api("/api/tasks",{method:"POST",body:JSON.stringify(payload)});
    closeModal(); await loadTasks(); toast("Task added to your plan.");
  } catch(error) {$("formError").textContent=error.message;}
});
$("taskList").addEventListener("click",async e=>{
  const toggle=e.target.closest("[data-toggle]");
  const del=e.target.closest("[data-delete]");
  try {
    if(toggle){const task=tasks.find(t=>t.id===Number(toggle.dataset.toggle));await api(`/api/tasks/${task.id}`,{method:"PATCH",body:JSON.stringify({completed:!task.completed})});await loadTasks();toast(task.completed?"Task reopened.":"Great work! Task completed.");}
    if(del){await api(`/api/tasks/${del.dataset.delete}`,{method:"DELETE"});await loadTasks();toast("Task deleted.");}
  } catch(error){toast(error.message);}
});
document.querySelectorAll(".filter-btn").forEach(btn=>btn.addEventListener("click",()=>{
  document.querySelectorAll(".filter-btn").forEach(b=>b.classList.remove("active"));
  btn.classList.add("active");currentFilter=btn.dataset.filter;renderTasks();
}));
$("todayLabel").textContent = new Date().toLocaleDateString(undefined,{weekday:"short",month:"short",day:"numeric",year:"numeric"});
$("taskDate").min = localDateString();
$("taskDate").value = localDateString();
loadTasks();
