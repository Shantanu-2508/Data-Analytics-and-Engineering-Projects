// CampusSync frontend/API bridge. Set window.CAMPUSSYNC_API_BASE before this
// script to use a separately hosted API; same-origin is the deployment default.
(function () {
  'use strict';

  var API_BASE = resolveApiBase();
  var TOKEN_KEY = 'cs_access_token';
  var USER_KEY = 'cs_user';
  var TIMETABLE_KEY = 'cs_timetable_cohort';
  var timetableGroups = null;
  var timetableView = 'today';
  var MODALS = {
    0: { endpoint: 'classes', kind: 'class' },
    1: { endpoint: 'tasks', kind: 'task', taskType: 'Task' },
    2: { endpoint: 'tasks', kind: 'task', taskType: 'Reminder' },
    3: { endpoint: 'events', kind: 'event' },
    4: { endpoint: 'announcements', kind: 'announcement' },
    8: { endpoint: 'events', kind: 'event' },
    9: { endpoint: 'tasks', kind: 'task', taskType: 'Task' }
  };

  function resolveApiBase() {
    if (window.CAMPUSSYNC_API_BASE) return String(window.CAMPUSSYNC_API_BASE).replace(/\/$/, '');
    if (location.protocol === 'file:') return 'http://127.0.0.1:8000/api';
    var isLoopback = location.hostname === 'localhost' || location.hostname === '127.0.0.1';
    var isStaticDevServer = isLoopback && ['5500', '5501'].indexOf(location.port) !== -1;
    if (isStaticDevServer) {
      return 'http://127.0.0.1:8000/api';
    }
    return new URL('/api', location.origin).toString().replace(/\/$/, '');
  }

  function getSession() {
    if (window.CampusSyncAuth && typeof window.CampusSyncAuth.getSession === 'function') {
      return window.CampusSyncAuth.getSession();
    }
    try {
      var token = sessionStorage.getItem(TOKEN_KEY);
      var user = JSON.parse(sessionStorage.getItem(USER_KEY) || 'null');
      return token && user ? { access_token: token, user: user } : null;
    } catch (err) {
      return null;
    }
  }

  async function request(path, options) {
    options = options || {};
    var headers = new Headers(options.headers || {});
    var session = getSession();
    if (session && session.access_token && !options.noAuth) {
      headers.set('Authorization', 'Bearer ' + session.access_token);
    }
    var body = options.body;
    if (body && !(body instanceof FormData) && typeof body !== 'string') {
      headers.set('Content-Type', 'application/json');
      body = JSON.stringify(body);
    }
    var response;
    try {
      response = await fetch(API_BASE + path, {
        method: options.method || 'GET',
        headers: headers,
        body: body,
        cache: 'no-store'
      });
    } catch (err) {
      var networkError = new Error('Could not reach CampusSync. Check that the API is running.');
      networkError.cause = err;
      throw networkError;
    }

    var data = null;
    if (response.status !== 204) {
      var raw = await response.text();
      if (raw) {
        try { data = JSON.parse(raw); } catch (err) { data = { detail: raw }; }
      }
    }
    if (!response.ok) {
      var error = new Error((data && data.detail) || ('Request failed (' + response.status + ')'));
      error.status = response.status;
      if (response.status === 401 && !options.noAuth && window.CampusSyncAuth) {
        window.CampusSyncAuth.expire('Your session expired. Please log in again.');
      }
      throw error;
    }
    return data;
  }

  function normalizeDate(value) {
    if (value == null || String(value).trim() === '') return null;
    var text = String(value).trim();
    var match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);
    if (!match) throw new Error('Dates must use YYYY-MM-DD.');
    var year = Number(match[1]), month = Number(match[2]), day = Number(match[3]);
    var parsed = new Date(year, month - 1, day);
    if (parsed.getFullYear() !== year || parsed.getMonth() !== month - 1 || parsed.getDate() !== day) {
      throw new Error('Enter a valid date.');
    }
    return text;
  }

  function currentUser() {
    var session = getSession();
    return session && session.user ? session.user : null;
  }

  function hasSession() {
    var session = getSession();
    return !!(session && session.access_token);
  }

  function mapItem(index, item) {
    var config = MODALS[index];
    if (!config) return item;
    if (config.kind === 'task') {
      if (item.task_type !== config.taskType) return null;
      return {
        id: item.id,
        name: item.name || 'Untitled Task',
        due: item.due_date || '',
        pr: item.priority || 'Medium',
        done: !!item.is_done,
        w: item.reminder_offset || '',
        task_type: item.task_type,
        user_id: currentUser() && currentUser().id
      };
    }
    if (config.kind === 'class') {
      return {
        id: item.id,
        name: item.name,
        type: item.item_type || 'Class',
        time: item.time || '09:00',
        user_id: item.user_id == null ? null : item.user_id
      };
    }
    if (config.kind === 'event') {
      return {
        id: item.id,
        name: item.name,
        club: item.club_name || 'Campus',
        time: item.time || '12:00',
        user_id: item.user_id == null ? null : item.user_id
      };
    }
    return {
      id: item.id,
      by: item.posted_by || 'CampusSync',
      msg: item.message || '',
      user_id: item.user_id == null ? null : item.user_id
    };
  }

  async function syncModalData(index) {
    var config = MODALS[index];
    if (!config || !hasSession() || !window.S || !window.draw) return;
    var data = await request('/' + config.endpoint);
    window.S[index] = data.map(function (item) { return mapItem(index, item); }).filter(Boolean);
    window.draw();
  }

  function handlesModal(index) {
    return !!(MODALS[index] && hasSession());
  }

  async function submitModal(index, values) {
    var config = MODALS[index];
    if (!config) throw new Error('This card is a local demo and has no API endpoint.');
    var payload;
    if (config.kind === 'task' && config.taskType === 'Task') {
      payload = {
        name: values.name || values.t || 'New Task',
        due_date: normalizeDate(values.due || values.d || values.date),
        priority: values.pr || 'Medium',
        task_type: 'Task'
      };
    } else if (config.kind === 'task') {
      payload = {
        name: values.name || 'Reminder',
        due_date: null,
        priority: 'Medium',
        task_type: 'Reminder',
        reminder_offset: values.w || null
      };
    } else if (config.kind === 'class') {
      payload = {
        name: values.name,
        item_type: values.type || 'Class',
        day_of_week: 'Today',
        time: values.time || null,
        room: null,
        item_date: null
      };
    } else if (config.kind === 'event') {
      payload = {
        name: values.name,
        club_name: values.club || 'Campus',
        time: values.time || null,
        event_date: null,
        duration_minutes: 60,
        room: null
      };
    } else {
      payload = { message: values.msg || '' };
    }
    await request('/' + config.endpoint, { method: 'POST', body: payload });
    await syncModalData(index);
  }

  async function toggleModalTask(index, item) {
    if (!item || !item.id) throw new Error('Task record ID is missing.');
    await request('/tasks/' + encodeURIComponent(item.id), {
      method: 'PATCH',
      body: { is_done: !item.done }
    });
    await syncModalData(index);
  }

  function canDeleteItem(item) {
    var user = currentUser();
    return !!(user && (user.role === 'Admin' || item.user_id === user.id));
  }

  async function clearModal(index) {
    var config = MODALS[index];
    var items = window.S && window.S[index] ? window.S[index].slice() : [];
    if (!config || !items.length) return;
    var deletable = items.filter(canDeleteItem);
    if (!deletable.length) throw new Error('You can only clear records you are allowed to delete.');
    var failed = false;
    for (var i = 0; i < deletable.length; i++) {
      try {
        await request('/' + config.endpoint + '/' + encodeURIComponent(deletable[i].id), { method: 'DELETE' });
      } catch (err) {
        failed = true;
        break;
      }
    }
    await syncModalData(index);
    if (failed || deletable.length !== items.length) {
      throw new Error('Your records were cleared where permitted; campus-wide records remain.');
    }
  }

  function appendEmpty(container, message) {
    var empty = document.createElement('div');
    empty.className = 'res empty';
    empty.textContent = message;
    container.replaceChildren(empty);
  }

  function renderTasks(tasks) {
    var container = document.getElementById('d-tasks');
    if (!container) return;
    container.replaceChildren();
    if (!tasks.length) {
      appendEmpty(container, 'No tasks yet. Add your first one above.');
      return;
    }
    tasks.forEach(function (task) {
      var row = document.createElement('div');
      row.className = 'res' + (task.is_done ? ' dn' : '');
      row.dataset.taskId = String(task.id);
      row.dataset.isDone = task.is_done ? 'true' : 'false';
      row.style.cursor = 'pointer';
      row.tabIndex = 0;
      row.setAttribute('role', 'button');
      row.setAttribute('aria-label', (task.is_done ? 'Mark incomplete: ' : 'Mark complete: ') + task.name);
      row.appendChild(document.createTextNode(task.is_done ? '✓ ' : '○ '));
      var name = document.createElement('b');
      name.textContent = task.name;
      row.appendChild(name);
      row.appendChild(document.createElement('br'));
      var detail = document.createElement('small');
      detail.textContent = (task.due_date ? 'Due ' + task.due_date : 'No deadline') + ' · ' + task.priority + ' priority · tap to tick it off';
      row.appendChild(detail);
      container.appendChild(row);
    });
  }

  function renderAnnouncements(announcements) {
    var container = document.getElementById('d-announcements');
    if (!container) return;
    container.replaceChildren();
    if (!announcements.length) {
      appendEmpty(container, 'No announcements yet.');
      return;
    }
    announcements.forEach(function (announcement) {
      var row = document.createElement('div');
      row.className = 'res';
      row.style.borderLeftColor = 'var(--mint)';
      row.appendChild(document.createTextNode('📢 '));
      var author = document.createElement('b');
      author.textContent = announcement.posted_by || 'CampusSync';
      row.appendChild(author);
      var message = document.createElement('div');
      message.textContent = announcement.message;
      row.appendChild(message);
      container.appendChild(row);
    });
  }

  function showPanelError(id, message) {
    var container = document.getElementById(id);
    if (!container) return;
    appendEmpty(container, message);
  }

  function readCohort() {
    try {
      var saved = JSON.parse(localStorage.getItem(TIMETABLE_KEY) || 'null');
      return saved && saved.branch && saved.division ? saved : null;
    } catch (err) {
      return null;
    }
  }

  function saveCohort(cohort) {
    try {
      localStorage.setItem(TIMETABLE_KEY, JSON.stringify(cohort));
    } catch (err) {
      /* Storage can be unavailable in private mode; the UI still works. */
    }
  }

  function uniqueValues(values) {
    var seen = [];
    values.forEach(function (value) {
      if (value != null && value !== '' && seen.indexOf(value) === -1) seen.push(value);
    });
    return seen;
  }

  function fillSelect(select, values, preferred, placeholder) {
    if (!select) return;
    select.replaceChildren();
    if (placeholder) {
      var blank = document.createElement('option');
      blank.value = '';
      blank.textContent = placeholder;
      select.appendChild(blank);
    }
    values.forEach(function (value) {
      var option = document.createElement('option');
      option.value = value;
      option.textContent = value;
      select.appendChild(option);
    });
    if (preferred && values.indexOf(preferred) !== -1) select.value = preferred;
    else if (!placeholder && values.length) select.value = values[0];
    else if (placeholder) select.value = '';
  }

  function todayName() {
    return ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'][
      new Date().getDay()
    ];
  }

  function toMinutes(value) {
    if (!value) return 0;
    var parts = String(value).split(':');
    return Number(parts[0]) * 60 + Number(parts[1]);
  }

  function formatTime(value) {
    if (!value) return '';
    var parts = String(value).split(':');
    var hours = Number(parts[0]);
    var suffix = hours >= 12 ? 'PM' : 'AM';
    return (hours % 12 || 12) + ':' + parts[1] + ' ' + suffix;
  }

  function syncCohortControls(preferred) {
    preferred = preferred || {};
    var groups = timetableGroups || [];
    var branchSelect = document.getElementById('tt-branch');
    var divisionSelect = document.getElementById('tt-division');
    if (!groups.length || !branchSelect || !divisionSelect) return false;

    fillSelect(branchSelect, uniqueValues(groups.map(function (group) { return group.branch; })), preferred.branch);
    var branch = branchSelect.value;
    var divisions = uniqueValues(
      groups.filter(function (group) { return group.branch === branch; }).map(function (group) {
        return group.division;
      })
    );
    fillSelect(divisionSelect, divisions, preferred.division);
    var division = divisionSelect.value;
    var scoped = groups.filter(function (group) {
      return group.branch === branch && group.division === division;
    });

    var batches = uniqueValues(scoped.map(function (group) { return group.lab_batch; }));
    var languageGroups = uniqueValues(scoped.map(function (group) { return group.language_group; }));
    var batchWrap = document.getElementById('tt-batch-wrap');
    var languageWrap = document.getElementById('tt-lang-wrap');
    var batchSelect = document.getElementById('tt-batch');
    var languageSelect = document.getElementById('tt-lang');

    if (batches.length) {
      batchWrap.hidden = false;
      fillSelect(batchSelect, batches, preferred.lab_batch, 'All batches');
    } else {
      batchWrap.hidden = true;
      if (batchSelect) batchSelect.replaceChildren();
    }
    if (languageGroups.length) {
      languageWrap.hidden = false;
      fillSelect(languageSelect, languageGroups, preferred.language_group, 'All groups');
    } else {
      languageWrap.hidden = true;
      if (languageSelect) languageSelect.replaceChildren();
    }
    return true;
  }

  function currentCohort() {
    var branchSelect = document.getElementById('tt-branch');
    var divisionSelect = document.getElementById('tt-division');
    var batchWrap = document.getElementById('tt-batch-wrap');
    var languageWrap = document.getElementById('tt-lang-wrap');
    var batchSelect = document.getElementById('tt-batch');
    var languageSelect = document.getElementById('tt-lang');
    var branch = branchSelect ? branchSelect.value : '';
    var division = divisionSelect ? divisionSelect.value : '';
    var batch = batchWrap && !batchWrap.hidden && batchSelect ? batchSelect.value : '';
    var language = languageWrap && !languageWrap.hidden && languageSelect ? languageSelect.value : '';

    var scoped = (timetableGroups || []).filter(function (group) {
      return group.branch === branch && group.division === division;
    });
    var match = scoped.filter(function (group) {
      return (!batch || group.lab_batch === batch) && (!language || group.language_group === language);
    })[0] || scoped[0];

    return {
      branch: branch,
      division: division,
      lab_batch: batch || null,
      language_group: language || null,
      academic_year: match ? match.academic_year : null,
      term: match ? match.term : null,
      campus: match ? match.campus : null
    };
  }

  function renderTimetable(entries) {
    var container = document.getElementById('d-timetable');
    if (!container) return;
    container.replaceChildren();

    if (!entries.length) {
      appendEmpty(
        container,
        timetableView === 'today'
          ? 'No classes scheduled for today.'
          : 'No classes are published for this cohort yet.'
      );
      return;
    }

    if (timetableView === 'today') {
      var minutes = new Date().getHours() * 60 + new Date().getMinutes();
      var current = null;
      var next = null;
      entries.forEach(function (item) {
        var start = toMinutes(item.start_time);
        var end = item.end_time ? toMinutes(item.end_time) : start + 60;
        if (start <= minutes && minutes < end) current = item;
        if (start >= minutes && (!next || start < toMinutes(next.start_time))) next = item;
      });
      var summary = document.createElement('div');
      summary.className = 'res';
      summary.style.borderLeftColor = 'var(--mint)';
      summary.textContent = current
        ? 'Now: ' + current.subject + (current.end_time ? ' until ' + formatTime(current.end_time) : '')
        : next
          ? 'Next: ' + next.subject + ' at ' + formatTime(next.start_time)
          : 'No more classes today.';
      container.appendChild(summary);
    }

    var currentDay = null;
    entries.forEach(function (item) {
      if (timetableView === 'week' && item.day_of_week !== currentDay) {
        currentDay = item.day_of_week;
        var heading = document.createElement('h4');
        heading.textContent = currentDay;
        heading.style.margin = '12px 0 2px';
        container.appendChild(heading);
      }

      var row = document.createElement('div');
      row.className = 'res';
      row.style.borderLeftColor = 'var(--blue)';
      var time = document.createElement('b');
      time.textContent = formatTime(item.start_time) + (item.end_time ? '–' + formatTime(item.end_time) : '');
      row.appendChild(time);
      row.appendChild(document.createTextNode('  ' + item.subject));
      if (item.lab_batch) row.appendChild(document.createTextNode(' [' + item.lab_batch + ']'));
      row.appendChild(document.createElement('br'));
      var detail = document.createElement('small');
      var bits = [];
      if (item.slot_type) bits.push(item.slot_type);
      if (item.faculty) bits.push(item.faculty);
      if (item.room) bits.push(item.room);
      detail.textContent = bits.join(' · ');
      row.appendChild(detail);
      container.appendChild(row);
    });

    var sources = uniqueValues(entries.map(function (item) { return item.source_file; }));
    if (sources.length) {
      var imported = entries
        .map(function (item) { return item.imported_at; })
        .filter(Boolean)
        .sort()
        .pop();
      var source = document.createElement('small');
      source.className = 'm-n';
      source.textContent = 'Source: ' + sources.join(', ');
      if (imported) {
        var when = new Date(imported);
        if (!isNaN(when.getTime())) source.textContent += ' · imported ' + when.toLocaleDateString();
      }
      container.appendChild(source);
    }
  }

  async function fetchTimetable() {
    var container = document.getElementById('d-timetable');
    if (!container) return;
    var cohort = currentCohort();
    if (!cohort.branch || !cohort.division) {
      appendEmpty(container, 'Choose a branch and division to load your timetable.');
      return;
    }
    saveCohort(cohort);

    var params = new URLSearchParams();
    params.set('branch', cohort.branch);
    params.set('division', cohort.division);
    if (cohort.academic_year) params.set('academic_year', cohort.academic_year);
    if (cohort.term) params.set('term', cohort.term);
    if (cohort.campus) params.set('campus', cohort.campus);
    if (cohort.lab_batch) params.set('lab_batch', cohort.lab_batch);
    if (cohort.language_group) params.set('language_group', cohort.language_group);
    if (timetableView === 'today') params.set('day_of_week', todayName());

    try {
      renderTimetable(await request('/timetable?' + params.toString()));
    } catch (err) {
      showPanelError('d-timetable', err.message);
    }
  }

  async function loadTimetable() {
    var container = document.getElementById('d-timetable');
    if (!container) return;
    try {
      if (!timetableGroups) {
        timetableGroups = await request('/timetable/groups');
      }
      if (!timetableGroups.length) {
        appendEmpty(container, 'No timetable data has been published yet.');
        var controls = document.getElementById('tt-controls');
        if (controls) controls.hidden = true;
        return;
      }
      var controls = document.getElementById('tt-controls');
      if (controls) controls.hidden = false;
      syncCohortControls(readCohort());
      await fetchTimetable();
    } catch (err) {
      showPanelError('d-timetable', err.message);
    }
  }

  async function loadDashboard() {
    if (!hasSession()) return;
    var jobs = [];
    if (document.getElementById('d-tasks')) {
      jobs.push(request('/tasks').then(renderTasks).catch(function (err) {
        showPanelError('d-tasks', err.message);
      }));
    }
    if (document.getElementById('d-announcements')) {
      jobs.push(request('/announcements').then(renderAnnouncements).catch(function (err) {
        showPanelError('d-announcements', err.message);
      }));
    }
    if (document.getElementById('d-timetable')) {
      jobs.push(loadTimetable());
    }
    await Promise.all(jobs);
  }

  async function createTask(input) {
    var name = String(input.name || '').trim();
    if (!name) throw new Error('Please enter a task name.');
    var dueDate = normalizeDate(input.due_date);
    await request('/tasks', {
      method: 'POST',
      body: { name: name, due_date: dueDate, priority: 'Medium', task_type: 'Task' }
    });
    await loadDashboard();
  }

  async function postAnnouncement(message) {
    message = String(message || '').trim();
    if (!message) throw new Error('Please enter an announcement.');
    await request('/announcements', { method: 'POST', body: { message: message } });
    await loadDashboard();
  }

  async function validateSession() {
    if (!hasSession()) return;
    try {
      var user = await request('/me');
      if (window.CampusSyncAuth) window.CampusSyncAuth.updateUser(user);
      await loadDashboard();
    } catch (err) {
      if (err.status !== 401 && window.CampusSyncAuth) {
        window.CampusSyncAuth.showError(err.message);
      }
    }
  }

  window.CampusSyncBridge = {
    apiBase: API_BASE,
    request: request,
    login: function (credentials) {
      return request('/login', { method: 'POST', body: credentials, noAuth: true });
    },
    register: function (account) {
      return request('/register', { method: 'POST', body: account, noAuth: true });
    },
    completeSetup: function (setupToken, password) {
      return request('/account/complete-setup', {
        method: 'POST',
        body: { setup_token: setupToken, password: password },
        noAuth: true
      });
    },
    hasSession: hasSession,
    handlesModal: handlesModal,
    syncModalData: syncModalData,
    submitModal: submitModal,
    toggleModalTask: toggleModalTask,
    clearModal: clearModal,
    loadDashboard: loadDashboard,
    loadTimetable: loadTimetable,
    createTask: createTask,
    postAnnouncement: postAnnouncement
  };

  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.grid .card').forEach(function (card, index) {
      card.addEventListener('click', function () {
        window.setTimeout(function () {
          syncModalData(index).catch(function (err) {
            var error = document.getElementById('m-e');
            if (error && window.cur === index) error.textContent = err.message;
          });
        }, 50);
      });
    });

    document.addEventListener('click', async function (event) {
      var taskRow = event.target.closest('#d-tasks [data-task-id]');
      if (!taskRow) return;
      try {
        taskRow.setAttribute('aria-busy', 'true');
        var taskId = encodeURIComponent(taskRow.dataset.taskId);
        await request('/tasks/' + taskId, {
          method: 'PATCH',
          body: { is_done: taskRow.dataset.isDone !== 'true' }
        });
        await loadDashboard();
      } catch (err) {
        showPanelError('d-tasks', err.message);
      }
    });

    document.addEventListener('keydown', function (event) {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      var taskRow = event.target.closest && event.target.closest('#d-tasks [data-task-id]');
      if (taskRow) {
        event.preventDefault();
        taskRow.click();
      }
    });

    document.addEventListener('submit', async function (event) {
      var form = event.target;
      if (!form || (form.id !== 't-form' && form.id !== 'a-post')) return;
      event.preventDefault();
      var submit = form.querySelector('[type="submit"]');
      if (submit) submit.disabled = true;
      try {
        if (form.id === 't-form') {
          await createTask({ name: form.elements.t.value, due_date: form.elements.d.value });
        } else {
          await postAnnouncement(form.elements.m.value);
        }
        form.reset();
      } catch (err) {
        showPanelError(form.id === 't-form' ? 'd-tasks' : 'd-announcements', err.message);
      } finally {
        if (submit) submit.disabled = false;
      }
    });

    document.addEventListener('change', function (event) {
      var id = event.target && event.target.id;
      if (['tt-branch', 'tt-division', 'tt-batch', 'tt-lang'].indexOf(id) === -1) return;
      var branch = document.getElementById('tt-branch');
      var division = document.getElementById('tt-division');
      var batch = document.getElementById('tt-batch');
      var language = document.getElementById('tt-lang');
      syncCohortControls({
        branch: branch ? branch.value : null,
        division: division ? division.value : null,
        lab_batch: batch ? batch.value || null : null,
        language_group: language ? language.value || null : null
      });
      fetchTimetable();
    });

    document.addEventListener('click', function (event) {
      var view = event.target.closest && event.target.closest('[data-tt-view]');
      if (!view) return;
      timetableView = view.getAttribute('data-tt-view');
      document.querySelectorAll('[data-tt-view]').forEach(function (button) {
        button.setAttribute('aria-pressed', String(button === view));
      });
      fetchTimetable();
    });

    window.addEventListener('hashchange', function () {
      if (location.hash === '#login') loadDashboard();
    });
    validateSession();
  });
})();
