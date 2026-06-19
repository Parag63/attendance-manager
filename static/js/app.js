/* ═══════════════════════════════════════════
   AttendX — Client-Side Interactivity
   ═══════════════════════════════════════════ */

document.addEventListener('DOMContentLoaded', () => {
    initSidebar();
    initToasts();
    initFileUploads();
    animateCounters();
});

/* ── Sidebar Toggle (Mobile) ── */
function initSidebar() {
    const toggle = document.getElementById('menu-toggle');
    const sidebar = document.getElementById('sidebar');
    if (!toggle || !sidebar) return;

    toggle.addEventListener('click', () => {
        sidebar.classList.toggle('open');
    });

    // Close on outside click
    document.addEventListener('click', (e) => {
        if (sidebar.classList.contains('open') &&
            !sidebar.contains(e.target) &&
            !toggle.contains(e.target)) {
            sidebar.classList.remove('open');
        }
    });
}

/* ── Auto-dismiss toasts ── */
function initToasts() {
    document.querySelectorAll('.toast[data-auto-dismiss]').forEach(toast => {
        const delay = parseInt(toast.dataset.autoDismiss) || 5000;
        setTimeout(() => {
            toast.style.animation = 'slideOutRight 0.3s ease-in forwards';
            setTimeout(() => toast.remove(), 300);
        }, delay);
    });
}

/* ── File upload area enhancements ── */
function initFileUploads() {
    document.querySelectorAll('.file-upload-area').forEach(area => {
        const input = area.querySelector('input[type="file"]');
        if (!input) return;

        input.addEventListener('change', () => {
            const textEl = area.querySelector('.upload-text');
            if (input.files.length > 0 && textEl) {
                textEl.textContent = input.files[0].name;
                area.style.borderColor = 'var(--success)';
                area.style.background = 'rgba(52,211,153,0.04)';
            }
        });

        // Drag and drop
        area.addEventListener('dragover', (e) => {
            e.preventDefault();
            area.style.borderColor = 'var(--accent)';
            area.style.background = 'rgba(124,92,252,0.06)';
        });
        area.addEventListener('dragleave', () => {
            area.style.borderColor = '';
            area.style.background = '';
        });
        area.addEventListener('drop', (e) => {
            e.preventDefault();
            area.style.borderColor = '';
            area.style.background = '';
            if (e.dataTransfer.files.length > 0) {
                input.files = e.dataTransfer.files;
                input.dispatchEvent(new Event('change'));
            }
        });
    });
}

/* ── Animate stat counters ── */
function animateCounters() {
    document.querySelectorAll('.stat-number[data-count]').forEach(el => {
        const target = parseInt(el.dataset.count) || 0;
        if (target === 0) return;
        let current = 0;
        const duration = 800;
        const step = Math.max(1, Math.ceil(target / (duration / 16)));
        const timer = setInterval(() => {
            current += step;
            if (current >= target) {
                current = target;
                clearInterval(timer);
            }
            el.textContent = current;
        }, 16);
    });
}

/* ── Slide out animation for toasts ── */
const style = document.createElement('style');
style.textContent = `@keyframes slideOutRight { to { opacity: 0; transform: translateX(80px); } }`;
document.head.appendChild(style);


/* ═══════════════════════════════════════════
   Modal System
   ═══════════════════════════════════════════ */

function getCSRFToken() {
    const cookie = document.cookie.split('; ').find(c => c.startsWith('csrftoken='));
    if (cookie) return cookie.split('=')[1];
    const input = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return input ? input.value : '';
}

function openModal(html) {
    closeModal();
    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.id = 'active-modal';
    overlay.innerHTML = html;
    document.body.appendChild(overlay);

    // Close on backdrop click
    overlay.addEventListener('click', (e) => {
        if (e.target === overlay) closeModal();
    });

    // Close on Escape
    document.addEventListener('keydown', _modalEscHandler);
}

function closeModal() {
    const overlay = document.getElementById('active-modal');
    if (!overlay) return;
    overlay.classList.add('closing');
    setTimeout(() => overlay.remove(), 200);
    document.removeEventListener('keydown', _modalEscHandler);
}

function _modalEscHandler(e) {
    if (e.key === 'Escape') closeModal();
}


/* ── Edit Modal for Students ── */
function openEditStudentModal(id) {
    fetch(`/api/students/${id}/`)
        .then(r => r.json())
        .then(data => {
            if (data.error) { alert(data.error); return; }
            const deptOptions = buildDeptOptions(data.department);
            const semOptions = buildSemOptions(data.semester);
            openModal(`
                <div class="modal-card">
                    <div class="modal-header">
                        <span class="modal-header-icon">✏️</span>
                        <h3>Edit Student</h3>
                        <button class="modal-close" onclick="closeModal()">×</button>
                    </div>
                    <form method="post" action="/students/${data.id}/edit/">
                        <input type="hidden" name="csrfmiddlewaretoken" value="${getCSRFToken()}">
                        <div class="modal-body">
                            <div class="form-grid">
                                <div class="form-group">
                                    <label>Student Name</label>
                                    <input class="form-input" name="name" value="${escapeHtml(data.name)}" required>
                                </div>
                                <div class="form-group">
                                    <label>Roll Number</label>
                                    <input class="form-input" name="roll_number" value="${escapeHtml(data.roll_number)}" required>
                                </div>
                                <div class="form-group">
                                    <label>Semester</label>
                                    <select class="form-select" name="semester">${semOptions}</select>
                                </div>
                                <div class="form-group">
                                    <label>Department</label>
                                    <select class="form-select" name="department">${deptOptions}</select>
                                </div>
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
                            <button type="submit" class="btn btn-primary">
                                <span class="btn-icon">💾</span> Save Changes
                            </button>
                        </div>
                    </form>
                </div>
            `);
        });
}


/* ── Delete Modal for Students ── */
function openDeleteStudentModal(id, name) {
    fetch(`/api/students/${id}/`)
        .then(r => r.json())
        .then(data => {
            if (data.error) { alert(data.error); return; }
            let cascadeHtml = '';
            if (data.enrollment_count > 0 || data.attendance_count > 0) {
                cascadeHtml = `
                    <div class="cascade-warning">
                        <span class="cascade-warning-icon">⚠️</span>
                        <div class="cascade-warning-text">
                            This will also delete:
                            <span>• ${data.enrollment_count} enrollment(s)</span>
                            <span>• ${data.attendance_count} attendance record(s)</span>
                        </div>
                    </div>
                `;
            }
            openModal(`
                <div class="modal-card modal-danger">
                    <div class="modal-header">
                        <span class="modal-header-icon">🗑️</span>
                        <h3>Delete Student</h3>
                        <button class="modal-close" onclick="closeModal()">×</button>
                    </div>
                    <div class="modal-body">
                        <p class="modal-danger-text">
                            Are you sure you want to delete <strong>${escapeHtml(name)}</strong>?
                            This action cannot be undone.
                        </p>
                        ${cascadeHtml}
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
                        <form method="post" action="/students/${id}/delete/" style="display:inline;">
                            <input type="hidden" name="csrfmiddlewaretoken" value="${getCSRFToken()}">
                            <button type="submit" class="btn btn-primary" style="background:var(--danger);">
                                <span class="btn-icon">🗑️</span> Delete
                            </button>
                        </form>
                    </div>
                </div>
            `);
        });
}


/* ── Edit Modal for Subjects ── */
function openEditSubjectModal(id) {
    fetch(`/api/subjects/${id}/`)
        .then(r => r.json())
        .then(data => {
            if (data.error) { alert(data.error); return; }
            const deptOptions = buildDeptOptions(data.department);
            const semOptions = buildSemOptions(data.semester);
            openModal(`
                <div class="modal-card">
                    <div class="modal-header">
                        <span class="modal-header-icon">✏️</span>
                        <h3>Edit Subject</h3>
                        <button class="modal-close" onclick="closeModal()">×</button>
                    </div>
                    <form method="post" action="/subjects/${data.id}/edit/">
                        <input type="hidden" name="csrfmiddlewaretoken" value="${getCSRFToken()}">
                        <div class="modal-body">
                            <div class="form-grid">
                                <div class="form-group">
                                    <label>Department</label>
                                    <select class="form-select" name="department">${deptOptions}</select>
                                </div>
                                <div class="form-group">
                                    <label>Semester</label>
                                    <select class="form-select" name="semester">${semOptions}</select>
                                </div>
                                <div class="form-group">
                                    <label>Subject Name</label>
                                    <input class="form-input" name="name" value="${escapeHtml(data.name)}" required>
                                </div>
                                <div class="form-group">
                                    <label>Subject Code</label>
                                    <input class="form-input" name="code" value="${escapeHtml(data.code)}" required>
                                </div>
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
                            <button type="submit" class="btn btn-primary">
                                <span class="btn-icon">💾</span> Save Changes
                            </button>
                        </div>
                    </form>
                </div>
            `);
        });
}


/* ── Delete Modal for Subjects ── */
function openDeleteSubjectModal(id, name) {
    fetch(`/api/subjects/${id}/`)
        .then(r => r.json())
        .then(data => {
            if (data.error) { alert(data.error); return; }
            let cascadeHtml = '';
            if (data.enrollment_count > 0 || data.attendance_count > 0) {
                cascadeHtml = `
                    <div class="cascade-warning">
                        <span class="cascade-warning-icon">⚠️</span>
                        <div class="cascade-warning-text">
                            This will also delete:
                            <span>• ${data.enrollment_count} enrollment(s)</span>
                            <span>• ${data.attendance_count} attendance record(s)</span>
                        </div>
                    </div>
                `;
            }
            openModal(`
                <div class="modal-card modal-danger">
                    <div class="modal-header">
                        <span class="modal-header-icon">🗑️</span>
                        <h3>Delete Subject</h3>
                        <button class="modal-close" onclick="closeModal()">×</button>
                    </div>
                    <div class="modal-body">
                        <p class="modal-danger-text">
                            Are you sure you want to delete <strong>${escapeHtml(name)}</strong>?
                            This action cannot be undone.
                        </p>
                        ${cascadeHtml}
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
                        <form method="post" action="/subjects/${id}/delete/" style="display:inline;">
                            <input type="hidden" name="csrfmiddlewaretoken" value="${getCSRFToken()}">
                            <button type="submit" class="btn btn-primary" style="background:var(--danger);">
                                <span class="btn-icon">🗑️</span> Delete
                            </button>
                        </form>
                    </div>
                </div>
            `);
        });
}


/* ── Unenroll Confirmation Modal ── */
function openUnenrollModal(enrollmentId, studentName, subjectCode) {
    openModal(`
        <div class="modal-card modal-danger">
            <div class="modal-header">
                <span class="modal-header-icon">🗑️</span>
                <h3>Unenroll Student</h3>
                <button class="modal-close" onclick="closeModal()">×</button>
            </div>
            <div class="modal-body">
                <p class="modal-danger-text">
                    Remove <strong>${escapeHtml(studentName)}</strong> from <strong>${escapeHtml(subjectCode)}</strong>?
                </p>
                <div class="cascade-warning">
                    <span class="cascade-warning-icon">⚠️</span>
                    <div class="cascade-warning-text">
                        All attendance records for this enrollment will be deleted.
                    </div>
                </div>
            </div>
            <div class="modal-footer">
                <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
                <form method="post" action="/enrollment/${enrollmentId}/delete/" style="display:inline;">
                    <input type="hidden" name="csrfmiddlewaretoken" value="${getCSRFToken()}">
                    <button type="submit" class="btn btn-primary" style="background:var(--danger);">
                        <span class="btn-icon">🗑️</span> Unenroll
                    </button>
                </form>
            </div>
        </div>
    `);
}


/* ── Delete Attendance Record Modal ── */
function openDeleteAttendanceModal(recordId, studentName) {
    openModal(`
        <div class="modal-card modal-danger">
            <div class="modal-header">
                <span class="modal-header-icon">🗑️</span>
                <h3>Delete Attendance Record</h3>
                <button class="modal-close" onclick="closeModal()">×</button>
            </div>
            <div class="modal-body">
                <p class="modal-danger-text">
                    Delete attendance record for <strong>${escapeHtml(studentName)}</strong>?
                    This action cannot be undone.
                </p>
            </div>
            <div class="modal-footer">
                <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
                <form method="post" action="/attendance/${recordId}/delete/" style="display:inline;">
                    <input type="hidden" name="csrfmiddlewaretoken" value="${getCSRFToken()}">
                    <button type="submit" class="btn btn-primary" style="background:var(--danger);">
                        <span class="btn-icon">🗑️</span> Delete
                    </button>
                </form>
            </div>
        </div>
    `);
}


/* ── Edit Attendance Status Modal ── */
function openEditAttendanceModal(recordId, studentName, currentStatus) {
    const isPresentChecked = currentStatus === 'Present' ? 'checked' : '';
    const isAbsentChecked = currentStatus === 'Absent' ? 'checked' : '';
    openModal(`
        <div class="modal-card">
            <div class="modal-header">
                <span class="modal-header-icon">✏️</span>
                <h3>Edit Attendance</h3>
                <button class="modal-close" onclick="closeModal()">×</button>
            </div>
            <form method="post" action="/attendance/${recordId}/edit/">
                <input type="hidden" name="csrfmiddlewaretoken" value="${getCSRFToken()}">
                <div class="modal-body">
                    <p style="color:var(--text-secondary);margin-bottom:16px;">
                        Change status for <strong style="color:var(--text-primary);">${escapeHtml(studentName)}</strong>
                    </p>
                    <div style="display:flex;gap:12px;">
                        <label style="flex:1;display:flex;align-items:center;gap:10px;padding:14px;border-radius:var(--radius-sm);border:2px solid ${currentStatus === 'Present' ? 'rgba(52,211,153,0.4)' : 'var(--border-glass)'};background:${currentStatus === 'Present' ? 'var(--success-bg)' : 'rgba(255,255,255,0.02)'};cursor:pointer;transition:all 0.2s;">
                            <input type="radio" name="status" value="Present" ${isPresentChecked} style="accent-color:var(--success);width:18px;height:18px;"
                                   onchange="this.closest('.modal-body').querySelectorAll('label').forEach(l=>l.style.borderColor='var(--border-glass)'); this.closest('label').style.borderColor='rgba(52,211,153,0.4)'; this.closest('label').style.background='var(--success-bg)'; this.closest('.modal-body').querySelectorAll('label')[1].style.background='rgba(255,255,255,0.02)';">
                            <span style="font-weight:600;color:var(--success);">✅ Present</span>
                        </label>
                        <label style="flex:1;display:flex;align-items:center;gap:10px;padding:14px;border-radius:var(--radius-sm);border:2px solid ${currentStatus === 'Absent' ? 'rgba(248,113,113,0.4)' : 'var(--border-glass)'};background:${currentStatus === 'Absent' ? 'var(--danger-bg)' : 'rgba(255,255,255,0.02)'};cursor:pointer;transition:all 0.2s;">
                            <input type="radio" name="status" value="Absent" ${isAbsentChecked} style="accent-color:var(--danger);width:18px;height:18px;"
                                   onchange="this.closest('.modal-body').querySelectorAll('label').forEach(l=>l.style.borderColor='var(--border-glass)'); this.closest('label').style.borderColor='rgba(248,113,113,0.4)'; this.closest('label').style.background='var(--danger-bg)'; this.closest('.modal-body').querySelectorAll('label')[0].style.background='rgba(255,255,255,0.02)';">
                            <span style="font-weight:600;color:var(--danger);">❌ Absent</span>
                        </label>
                    </div>
                </div>
                <div class="modal-footer">
                    <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
                    <button type="submit" class="btn btn-primary">
                        <span class="btn-icon">💾</span> Save
                    </button>
                </div>
            </form>
        </div>
    `);
}


/* ── Helper Utilities ── */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

const DEPARTMENTS = ['BT', 'AET', 'IT', 'CSE', 'ECE'];
const SEMESTERS = ['1','2','3','4','5','6','7','8'];

function buildDeptOptions(selected) {
    return DEPARTMENTS.map(d =>
        `<option value="${d}" ${d === selected ? 'selected' : ''}>${d}</option>`
    ).join('');
}

function buildSemOptions(selected) {
    return SEMESTERS.map(s =>
        `<option value="${s}" ${s === selected ? 'selected' : ''}>Semester ${s}</option>`
    ).join('');
}

