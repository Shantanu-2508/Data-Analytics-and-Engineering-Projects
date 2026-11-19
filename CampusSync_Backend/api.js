// CampusSync frontend/API bridge. Set window.CAMPUSSYNC_API_BASE before this
// script to use a separately hosted API; same-origin is the deployment default.
(function () {
  'use strict';

  var API_BASE = resolveApiBase();
  var TOKEN_KEY = 'cs_access_token';
  var USER_KEY = 'cs_user';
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

    window.addEventListener('hashchange', function () {
      if (location.hash === '#login') loadDashboard();
    });
    validateSession();
  });
})();
