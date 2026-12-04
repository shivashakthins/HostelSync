// ── Live Clock ───────────────────────────────────────────────
function updateClock() {
  const el = document.getElementById('live-time');
  if (el) {
    el.textContent = new Date().toLocaleTimeString('en-IN', {
      hour: '2-digit', minute: '2-digit', second: '2-digit'
    });
  }
}
setInterval(updateClock, 1000);
updateClock();

// ── Section Navigation ────────────────────────────────────────
function showSection(name) {
  document.querySelectorAll('.content-section').forEach(s => s.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(a => a.classList.remove('active'));
  const sec = document.getElementById('section-' + name);
  if (sec) sec.classList.add('active');
  // Mark clicked nav item active
  document.querySelectorAll('.nav-item').forEach(a => {
    if (a.getAttribute('onclick') && a.getAttribute('onclick').includes("'" + name + "'")) {
      a.classList.add('active');
    }
  });
  return false; // prevent anchor jump
}

// ── Toast ─────────────────────────────────────────────────────
function showToast(msg, ok = true) {
  const t = document.getElementById('toast');
  if (!t) return;
  t.textContent = msg;
  t.className = 'toast ' + (ok ? 'toast-success' : 'toast-error') + ' show';
  setTimeout(() => { t.className = 'toast'; }, 3200);
}

// ── Mark Attendance ──────────────────────────────────────────
async function markAttendance(period) {
  const mealToggle = document.getElementById(period + '-meal');
  const mealOpt    = mealToggle ? mealToggle.checked : true;
  const btn        = document.getElementById(period + '-mark-btn');

  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Marking…';
  }

  try {
    const res = await fetch('/student/mark_attendance', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ period, meal: mealOpt })
    });
    const data = await res.json();

    showToast(data.message, data.success);

    if (data.success) {
      // Small delay then reload to show marked state
      setTimeout(() => location.reload(), 1200);
    } else {
      if (btn) {
        btn.disabled = false;
        btn.textContent = `Mark ${period.charAt(0).toUpperCase() + period.slice(1)} Attendance`;
      }
    }
  } catch (err) {
    showToast('Network error. Please try again.', false);
    if (btn) {
      btn.disabled = false;
      btn.textContent = `Mark ${period.charAt(0).toUpperCase() + period.slice(1)} Attendance`;
    }
  }
}
