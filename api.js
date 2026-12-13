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
  var missingSearchTimer = null;
  var missingSearchSequence = 0;
  var activeTimetablePreview = null;
  window.CS_TIMETABLE_VIEW = timetableView;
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
      var networkMessage = location.protocol === 'file:'
        ? 'This page was opened as a local file. Start the CampusSync API, then open http://127.0.0.1:8000/ to sign in.'
        : 'Could not reach CampusSync. Check that the API is running.';
      var networkError = new Error(networkMessage);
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

  async function openMaterial(resource, options) {
    options = options || {};
    var session = getSession();
    if (!session || !session.access_token) throw new Error('Log in to open this material.');
    var openInTab = !!options.openInTab;
    var viewer = openInTab ? window.open('about:blank', '_blank') : null;
    if (viewer) viewer.opener = null;
    var headers = new Headers({ Authorization: 'Bearer ' + session.access_token });
    var response;
    try {
      response = await fetch(API_BASE + '/materials/' + encodeURIComponent(resource.id) + '/file', {
        headers: headers,
        cache: 'no-store'
      });
    } catch (error) {
      if (viewer) viewer.close();
      throw new Error('Could not reach CampusSync to open this file.');
    }
    if (!response.ok) {
      var payload = null;
      try { payload = await response.json(); } catch (error) {}
      if (viewer) viewer.close();
      throw new Error(payload && payload.detail ? payload.detail : 'This file could not be opened.');
    }
    var blob = await response.blob();
    var objectUrl = URL.createObjectURL(blob);
    if (viewer && options.openInTab) {
      viewer.location.replace(objectUrl);
      window.setTimeout(function () { URL.revokeObjectURL(objectUrl); }, 120000);
      return;
    }
    if (viewer) viewer.close();
    var link = document.createElement('a');
    link.href = objectUrl;
    link.download = resource.download_name || resource.title || 'CampusSync material';
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(function () { URL.revokeObjectURL(objectUrl); }, 60000);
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
      var card = document.createElement('article');
      card.className = 'announcement-card';

      var header = document.createElement('div');
      header.className = 'announcement-card-head';
      var labels = document.createElement('div');
      labels.className = 'announcement-labels';
      if (announcement.category) {
        var category = document.createElement('span');
        category.className = 'announcement-category';
        category.textContent = announcement.category;
        labels.appendChild(category);
      }
      if (announcement.source_channel) {
        var source = document.createElement('span');
        source.className = 'announcement-source';
        source.textContent = announcement.source_channel;
        labels.appendChild(source);
      }
      header.appendChild(labels);
      if (announcement.source_published_at) {
        var date = document.createElement('time');
        date.className = 'announcement-date';
        date.dateTime = announcement.source_published_at;
        var sourceDate = new Date(announcement.source_published_at + 'T12:00:00');
        date.textContent = isNaN(sourceDate.getTime()) ? announcement.source_published_at :
          new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', year: 'numeric' }).format(sourceDate);
        header.appendChild(date);
      }
      card.appendChild(header);

      var titleText = announcement.title || announcement.organizer || announcement.posted_by || 'Campus notice';
      var title = document.createElement('h3');
      title.className = 'announcement-title';
      title.textContent = titleText;
      card.appendChild(title);
      if (announcement.organizer && announcement.title) {
        var organizer = document.createElement('p');
        organizer.className = 'announcement-organizer';
        organizer.textContent = announcement.organizer;
        card.appendChild(organizer);
      }

      if (announcement.message) {
        var message = document.createElement('p');
        message.className = 'announcement-summary';
        message.textContent = announcement.message;
        card.appendChild(message);
      }

      var facts = [];
      if (announcement.audience) facts.push(['For', announcement.audience]);
      if (announcement.event_start_at) facts.push([announcement.event_label || 'When', formatAnnouncementRange(announcement.event_start_at, announcement.event_end_at)]);
      if (announcement.event_mode) facts.push(['Mode', announcement.event_mode]);
      if (facts.length) {
        var factList = document.createElement('dl');
        factList.className = 'announcement-facts';
        facts.forEach(function (fact) {
          var item = document.createElement('div');
          var term = document.createElement('dt');
          term.textContent = fact[0];
          var value = document.createElement('dd');
          value.textContent = fact[1];
          item.appendChild(term);
          item.appendChild(value);
          factList.appendChild(item);
        });
        card.appendChild(factList);
      }

      (Array.isArray(announcement.details) ? announcement.details : []).forEach(function (section) {
        if (!section || typeof section !== 'object') return;
        var detail = document.createElement('section');
        detail.className = 'announcement-detail';
        if (section.heading) {
          var heading = document.createElement('h4');
          heading.textContent = section.heading;
          detail.appendChild(heading);
        }
        if (section.intro) {
          var intro = document.createElement('p');
          intro.textContent = section.intro;
          detail.appendChild(intro);
        }
        if (Array.isArray(section.bullets) && section.bullets.length) {
          var bullets = document.createElement('ul');
          section.bullets.forEach(function (text) {
            var bullet = document.createElement('li');
            bullet.textContent = text;
            bullets.appendChild(bullet);
          });
          detail.appendChild(bullets);
        }
        card.appendChild(detail);
      });

      var actions = document.createElement('div');
      actions.className = 'announcement-actions';
      var registrationUrl = safeAnnouncementURL(announcement.registration_url);
      if (registrationUrl) {
        var register = document.createElement('a');
        register.className = 'announcement-register';
        register.href = registrationUrl;
        register.target = '_blank';
        register.rel = 'noopener noreferrer';
        register.textContent = 'Open registration form ↗';
        actions.appendChild(register);
      }
      if (announcement.contact_info) {
        var contact = document.createElement('p');
        contact.className = 'announcement-contact';
        contact.textContent = announcement.contact_info;
        actions.appendChild(contact);
      }
      if (actions.childNodes.length) card.appendChild(actions);
      if (announcement.source_reference) {
        var reference = document.createElement('p');
        reference.className = 'announcement-source-reference';
        reference.textContent = 'Source note: ' + announcement.source_reference;
        card.appendChild(reference);
      }
      container.appendChild(card);
    });
  }

  function renderMissingThings(items) {
    var container = document.getElementById('d-missing');
    if (!container) return;
    container.querySelectorAll('img[data-object-url]').forEach(function (image) {
      URL.revokeObjectURL(image.dataset.objectUrl);
    });
    container.replaceChildren();
    if (!items.length) {
      appendEmpty(container, 'No reports match these filters. If something is missing, add a report above.');
      return;
    }
    items.forEach(function (item) {
      var card = document.createElement('article');
      card.className = 'missing-card missing-card-' + String(item.item_type || '').toLowerCase();
      var head = document.createElement('div');
      head.className = 'missing-card-head';
      var labels = document.createElement('div');
      labels.className = 'missing-labels';
      var kind = document.createElement('span');
      kind.className = 'missing-kind';
      kind.textContent = item.item_type || 'Report';
      labels.appendChild(kind);
      if (item.category) {
        var category = document.createElement('span');
        category.className = 'missing-category';
        category.textContent = item.category;
        labels.appendChild(category);
      }
      if (item.source_channel) {
        var source = document.createElement('span');
        source.className = 'missing-category';
        source.textContent = 'From ' + item.source_channel;
        labels.appendChild(source);
      }
      head.appendChild(labels);
      var status = document.createElement('span');
      status.className = 'missing-status missing-status-' + String(item.status || '').toLowerCase();
      status.textContent = item.status || 'Open';
      head.appendChild(status);
      card.appendChild(head);

      var title = document.createElement('h3');
      title.className = 'missing-title';
      title.textContent = item.item_name || 'Unnamed item';
      card.appendChild(title);
      if (item.image_url) {
        var image = document.createElement('img');
        image.className = 'missing-image';
        image.alt = item.item_name ? 'Photo of ' + item.item_name : 'Photo of the reported item';
        image.loading = 'lazy';
        image.decoding = 'async';
        image.hidden = true;
        try {
          image.src = new URL(item.image_url, window.CampusSyncBridge.apiBase).href;
        } catch (_) {
          image.src = item.image_url;
        }
        card.appendChild(image);
        loadMissingThingImage(image, item.image_url);
      }
      if (item.description) {
        var description = document.createElement('p');
        description.className = 'missing-description';
        description.textContent = item.description;
        card.appendChild(description);
      }

      var metadata = document.createElement('p');
      metadata.className = 'missing-metadata';
      var place = document.createElement('b');
      place.textContent = item.item_type === 'Lost' ? 'Last seen: ' : 'Found at: ';
      metadata.appendChild(place);
      metadata.appendChild(document.createTextNode(item.location || 'Location not listed'));
      if (item.item_date) {
        var parsed = new Date(item.item_date + 'T12:00:00');
        var displayDate = isNaN(parsed.getTime()) ? item.item_date : new Intl.DateTimeFormat(undefined, {
          day: 'numeric', month: 'short', year: 'numeric'
        }).format(parsed);
        metadata.appendChild(document.createTextNode(' · ' + displayDate));
      }
      if (item.time_note) metadata.appendChild(document.createTextNode(' · ' + item.time_note));
      card.appendChild(metadata);

      if (item.contact_instructions) {
        var instructions = document.createElement('p');
        instructions.className = 'missing-instructions';
        instructions.textContent = 'Return instructions: ' + item.contact_instructions;
        card.appendChild(instructions);
      }
      var footer = document.createElement('div');
      footer.className = 'missing-card-footer';
      var reporter = document.createElement('small');
      reporter.textContent = 'Reported by ' + (item.reported_by || 'CampusSync user');
      footer.appendChild(reporter);
      if (item.can_manage) {
        var toggle = document.createElement('button');
        toggle.type = 'button';
        toggle.className = 'quiet-button missing-status-action';
        toggle.dataset.missingId = String(item.id);
        toggle.dataset.nextStatus = item.status === 'Open' ? 'Resolved' : 'Open';
        toggle.textContent = item.status === 'Open' ? 'Mark resolved' : 'Reopen report';
        footer.appendChild(toggle);
      }
      card.appendChild(footer);
      container.appendChild(card);
    });
  }

  async function loadMissingThingImage(image, imagePath) {
    var session = getSession();
    if (!session || !session.access_token) {
      image.hidden = true;
      return;
    }
    try {
      var response = await fetch(new URL(imagePath, API_BASE).href, {
        headers: { Authorization: 'Bearer ' + session.access_token },
        cache: 'no-store'
      });
      if (!response.ok) throw new Error('Photo unavailable');
      var objectUrl = URL.createObjectURL(await response.blob());
      if (!image.isConnected) {
        URL.revokeObjectURL(objectUrl);
        return;
      }
      image.src = objectUrl;
      image.dataset.objectUrl = objectUrl;
      image.hidden = false;
    } catch (_) {
      if (image.isConnected) image.hidden = true;
    }
  }

  async function loadMissingThings() {
    var container = document.getElementById('d-missing');
    if (!container) return;
    var requestSequence = ++missingSearchSequence;
    var kind = document.getElementById('missing-kind-filter');
    var status = document.getElementById('missing-status-filter');
    var search = document.getElementById('missing-query');
    var term = search ? search.value.trim() : '';
    if (term.length === 1) {
      appendEmpty(container, 'Enter at least two characters to search.');
      return;
    }
    var params = new URLSearchParams();
    params.set('item_type', kind ? kind.value : 'All');
    params.set('status', status ? status.value : 'Open');
    params.set('limit', '30');
    if (term.length >= 2) params.set('q', term);
    try {
      var items = await request('/missing-things?' + params.toString());
      if (requestSequence !== missingSearchSequence || container !== document.getElementById('d-missing')) return;
      renderMissingThings(items);
    } catch (err) {
      if (requestSequence === missingSearchSequence) showPanelError('d-missing', err.message);
    }
  }

  function formatAnnouncementRange(start, end) {
    function format(value) {
      var date = new Date(value);
      return isNaN(date.getTime()) ? String(value) : new Intl.DateTimeFormat(undefined, {
        day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit'
      }).format(date);
    }
    return format(start) + (end ? ' – ' + format(end) : '');
  }

  function safeAnnouncementURL(value) {
    if (!value) return null;
    try {
      var url = new URL(value, window.location.origin);
      return url.protocol === 'https:' ? url.href : null;
    } catch (_) {
      return null;
    }
  }

  function renderEvents(events) {
    var container = document.getElementById('d-events');
    if (!container) return;
    container.replaceChildren();
    var rows = events.slice().sort(function (a, b) {
      return String(a.event_date || '9999-99-99').localeCompare(String(b.event_date || '9999-99-99')) ||
        String(a.time || '').localeCompare(String(b.time || ''));
    });
    if (!rows.length) {
      appendEmpty(container, 'No events yet. Add a club meetup or campus date.');
      return;
    }
    var user = currentUser();
    rows.forEach(function (item) {
      var row = document.createElement('article');
      row.className = 'event-row';
      var date = document.createElement('span');
      date.className = 'event-date';
      if (item.event_date) {
        var parsed = new Date(item.event_date + 'T12:00:00');
        date.textContent = isNaN(parsed.getTime())
          ? item.event_date
          : new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', weekday: 'short' }).format(parsed);
      } else {
        date.textContent = 'Date to come';
      }
      var details = document.createElement('div');
      details.className = 'event-detail';
      var title = document.createElement('b');
      title.textContent = item.name;
      var meta = document.createElement('small');
      var pieces = [];
      if (item.club_name) pieces.push(item.club_name);
      if (item.time) pieces.push(formatTime(item.time));
      if (item.duration_minutes) pieces.push(item.duration_minutes + ' min');
      if (item.room) pieces.push(item.room);
      meta.textContent = pieces.join(' · ') || 'Details coming soon';
      details.append(title, meta);
      row.append(date, details);
      var canDelete = user && (user.role === 'Admin' || item.user_id === user.id);
      if (canDelete) {
        var remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'event-delete';
        remove.dataset.deleteEventId = String(item.id);
        remove.setAttribute('aria-label', 'Remove event: ' + item.name);
        remove.textContent = '×';
        row.appendChild(remove);
      }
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

  function localDateString(value) {
    var date = value instanceof Date ? value : new Date(value);
    return date.getFullYear() + '-' + String(date.getMonth() + 1).padStart(2, '0') + '-' + String(date.getDate()).padStart(2, '0');
  }

  function formatNoticeDate(value) {
    var parts = String(value || '').split('-').map(Number);
    if (parts.length !== 3 || !parts[0] || !parts[1] || !parts[2]) return String(value || 'Date to be confirmed');
    return new Date(parts[0], parts[1] - 1, parts[2]).toLocaleDateString(undefined, {
      weekday: 'short', month: 'short', day: 'numeric'
    });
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

  function scheduleChangeFacts(item) {
    var facts = [];
    var dateLabel = formatNoticeDate(item.effective_from);
    if (item.effective_to && item.effective_to !== item.effective_from) {
      dateLabel += ' – ' + formatNoticeDate(item.effective_to);
    }
    facts.push(dateLabel);
    if (item.subject) facts.push(item.subject);
    else if (item.subject_code) facts.push(item.subject_code);
    if (item.old_start_time && item.start_time) facts.push(formatTime(item.old_start_time) + ' → ' + formatTime(item.start_time));
    else if (item.start_time) facts.push(formatTime(item.start_time) + (item.end_time ? '–' + formatTime(item.end_time) : ''));
    if (item.old_room && item.room) facts.push(item.old_room + ' → ' + item.room);
    else if (item.room) facts.push('Room ' + item.room);
    if (item.mode) facts.push(item.mode);
    if (item.lab_batch) facts.push('Lab ' + item.lab_batch);
    if (item.language_group) facts.push('Language ' + item.language_group);
    return facts;
  }

  function appendScheduleChange(container, item, adminMode) {
    var card = document.createElement('article');
    card.className = 'res schedule-change-card';
    var top = document.createElement('div');
    top.className = 'schedule-change-top';
    var heading = document.createElement('h3');
    heading.textContent = item.title;
    var badge = document.createElement('span');
    badge.className = 'schedule-change-type';
    badge.textContent = item.change_type.replace(/([a-z])([A-Z])/g, '$1 $2');
    top.append(heading, badge);
    card.appendChild(top);

    var message = document.createElement('p');
    message.className = 'schedule-change-message';
    message.textContent = item.message;
    card.appendChild(message);

    var facts = document.createElement('p');
    facts.className = 'schedule-change-facts';
    facts.textContent = scheduleChangeFacts(item).join(' · ');
    card.appendChild(facts);

    var target = [item.campus, item.branch, item.division, item.academic_year, item.term]
      .filter(Boolean).join(' · ');
    if (adminMode && target) {
      var audience = document.createElement('small');
      audience.className = 'schedule-change-provenance';
      audience.textContent = 'Target: ' + target + (item.lab_batch ? ' · ' + item.lab_batch : '') + (item.language_group ? ' · ' + item.language_group : '');
      card.appendChild(audience);
    }

    var provenance = document.createElement('small');
    provenance.className = 'schedule-change-provenance';
    provenance.textContent = 'Source: ' + item.source_channel + (item.source_reference ? ' · ' + item.source_reference : '');
    card.appendChild(provenance);

    if (adminMode && item.is_active) {
      var deactivate = document.createElement('button');
      deactivate.type = 'button';
      deactivate.className = 'quiet-button schedule-change-deactivate';
      deactivate.dataset.deactivateScheduleChange = String(item.id);
      deactivate.textContent = 'Unpublish';
      card.appendChild(deactivate);
    } else if (adminMode && !item.is_active) {
      var inactive = document.createElement('small');
      inactive.className = 'schedule-change-provenance';
      inactive.textContent = 'Unpublished';
      card.appendChild(inactive);
    }
    container.appendChild(card);
  }

  function renderScheduleChanges(items) {
    var container = document.getElementById('d-schedule-changes');
    if (!container) return;
    container.replaceChildren();
    if (!items.length) {
      appendEmpty(container, 'No published schedule changes for this cohort in the next 7 days.');
      return;
    }
    items.forEach(function (item) { appendScheduleChange(container, item, false); });
  }

  async function loadScheduleChanges(cohort) {
    var container = document.getElementById('d-schedule-changes');
    if (!container) return;
    if (!cohort.branch || !cohort.division) {
      appendEmpty(container, 'Choose a branch and division to see schedule changes for your cohort.');
      return;
    }
    var start = new Date();
    start.setHours(0, 0, 0, 0);
    var end = new Date(start);
    end.setDate(end.getDate() + 6);
    var params = new URLSearchParams({
      start_date: localDateString(start),
      end_date: localDateString(end),
      branch: cohort.branch,
      division: cohort.division
    });
    ['campus', 'academic_year', 'term', 'lab_batch', 'language_group'].forEach(function (key) {
      if (cohort[key]) params.set(key, cohort[key]);
    });
    try {
      renderScheduleChanges(await request('/timetable/changes?' + params.toString()));
    } catch (err) {
      showPanelError('d-schedule-changes', err.message);
    }
  }

  async function loadAdminScheduleChanges() {
    var container = document.getElementById('d-admin-schedule-changes');
    if (!container) return;
    try {
      var items = await request('/admin/schedule-changes?limit=50');
      container.replaceChildren();
      if (!items.length) {
        appendEmpty(container, 'No dated schedule changes have been published.');
        return;
      }
      items.forEach(function (item) { appendScheduleChange(container, item, true); });
    } catch (err) {
      showPanelError('d-admin-schedule-changes', err.message);
    }
  }

  function renderTimetableImportPreview(preview) {
    var host = document.getElementById('d-timetable-import-preview');
    if (!host) return;
    host.replaceChildren();
    var heading = document.createElement('h3');
    heading.textContent = 'Review: ' + preview.source_file;
    host.appendChild(heading);
    var summary = document.createElement('p');
    summary.className = 'fine-print';
    summary.textContent = preview.replace_existing
      ? 'Replacement selected: ' + preview.would_replace + ' current rows will be removed; ' + preview.total + ' rows will be imported.'
      : 'Merge selected: ' + preview.inserted + ' new rows, ' + preview.updated + ' matching rows updated, ' + preview.skipped + ' duplicates skipped.';
    host.appendChild(summary);
    (preview.groups || []).forEach(function (group) {
      var cohort = document.createElement('p');
      cohort.className = 'import-cohort-line';
      cohort.textContent = [group.academic_year, 'Term ' + group.term, group.branch + ' ' + group.division].join(' · ');
      host.appendChild(cohort);
    });
    var sampleHeading = document.createElement('h4');
    sampleHeading.textContent = 'Sample parsed rows';
    host.appendChild(sampleHeading);
    var rows = document.createElement('div');
    rows.className = 'timetable-import-samples';
    (preview.sample_rows || []).slice(0, 12).forEach(function (item) {
      var row = document.createElement('p');
      row.className = 'res';
      var time = [item.start_time, item.end_time].filter(Boolean).join('–');
      var details = [item.day_of_week, time, item.subject, item.subject_code, item.faculty, item.room, item.lab_batch]
        .filter(Boolean);
      row.textContent = details.join(' · ');
      rows.appendChild(row);
    });
    host.appendChild(rows);
    if (activeTimetablePreview) {
      var publish = document.createElement('button');
      publish.type = 'button';
      publish.id = 'timetable-import-apply';
      publish.className = 'btn primary';
      publish.textContent = 'Publish reviewed timetable';
      host.appendChild(publish);
      var expires = document.createElement('small');
      expires.className = 'schedule-change-provenance';
      expires.textContent = 'This preview is bound to the selected PDF and expires in 20 minutes.';
      host.appendChild(expires);
    }
  }

  async function previewTimetableImport(form) {
    activeTimetablePreview = null;
    var host = document.getElementById('d-timetable-import-preview');
    if (host) host.replaceChildren();
    var fileInput = form.querySelector('#timetable-import-file');
    var file = fileInput && fileInput.files && fileInput.files[0];
    if (!file) throw new Error('Choose a timetable PDF first.');
    var payload = new FormData();
    payload.append('file', file);
    var replace = !!form.elements.replace.checked;
    var endpoint = '/admin/timetable/import/preview?replace=' + String(replace);
    var preview = await request(endpoint, { method: 'POST', body: payload });
    activeTimetablePreview = { id: preview.preview_id, fileName: file.name, size: file.size };
    renderTimetableImportPreview(preview);
  }

  async function applyTimetableImport() {
    var form = document.getElementById('timetable-import-form');
    var host = document.getElementById('d-timetable-import-preview');
    var fileInput = document.getElementById('timetable-import-file');
    var file = fileInput && fileInput.files && fileInput.files[0];
    if (!activeTimetablePreview || !file) throw new Error('Create a fresh preview for the selected PDF.');
    if (file.name !== activeTimetablePreview.fileName || file.size !== activeTimetablePreview.size) {
      throw new Error('The selected file changed. Preview it again before publishing.');
    }
    var button = document.getElementById('timetable-import-apply');
    if (button) button.disabled = true;
    try {
      var payload = new FormData();
      payload.append('file', file);
      var result = await request('/admin/timetable/import?preview_id=' + encodeURIComponent(activeTimetablePreview.id), {
        method: 'POST', body: payload
      });
      activeTimetablePreview = null;
      if (form) form.reset();
      if (host) {
        host.replaceChildren();
        var success = document.createElement('p');
        success.className = 'res import-success';
        success.textContent = 'Imported ' + result.total + ' timetable rows from ' + result.source_file + '.';
        host.appendChild(success);
      }
      await loadDashboard();
    } catch (err) {
      if (button) button.disabled = false;
      throw err;
    }
  }

  async function loadTimetableImportHistory() {
    var host = document.getElementById('d-timetable-import-history');
    if (!host) return;
    try {
      var records = await request('/admin/timetable/imports?limit=20');
      host.replaceChildren();
      var heading = document.createElement('h3');
      heading.textContent = 'Recent imports';
      host.appendChild(heading);
      if (!records.length) {
        appendEmpty(host, 'No timetable PDF imports have been published yet.');
        return;
      }
      records.forEach(function (record) {
        var row = document.createElement('article');
        row.className = 'res timetable-import-history-row';
        var title = document.createElement('b');
        title.textContent = record.source_file;
        var detail = document.createElement('small');
        var groups = (record.groups || []).map(function (group) {
          return group.branch + ' ' + group.division + ' · ' + group.term;
        }).join(', ');
        var imported = record.imported_at ? new Date(record.imported_at).toLocaleString() : '';
        detail.textContent = [groups, record.row_count + ' rows', imported].filter(Boolean).join(' · ');
        row.append(title, detail);
        host.appendChild(row);
      });
    } catch (err) {
      showPanelError('d-timetable-import-history', err.message);
    }
  }

  async function fetchTimetable() {
    var container = document.getElementById('d-timetable');
    if (!container) return;
    var cohort = currentCohort();
    if (!cohort.branch || !cohort.division) {
      appendEmpty(container, 'Choose a branch and division to load your timetable.');
      loadScheduleChanges(cohort);
      return;
    }
    saveCohort(cohort);
    loadScheduleChanges(cohort);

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
      var entries = await request('/timetable?' + params.toString());
      window.CS_TIMETABLE_ENTRIES = entries;
      renderTimetable(entries);
      window.dispatchEvent(new CustomEvent('campussync:timetable-loaded', { detail: entries }));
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
    if (document.getElementById('d-admin-schedule-changes')) jobs.push(loadAdminScheduleChanges());
    if (document.getElementById('d-timetable-import-history')) jobs.push(loadTimetableImportHistory());
    if (document.getElementById('d-missing')) jobs.push(loadMissingThings());
    if (document.getElementById('d-events')) {
      jobs.push(request('/events').then(renderEvents).catch(function (err) {
        showPanelError('d-events', err.message);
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

  function normalizeDateTime(value) {
    value = String(value || '').trim();
    if (!value) return null;
    var date = new Date(value);
    return isNaN(date.getTime()) ? null : date.toISOString();
  }

  async function postAnnouncement(input) {
    input = input || {};
    var message = String(input.message || '').trim();
    if (!message) throw new Error('Please enter an announcement.');
    await request('/announcements', {
      method: 'POST',
      body: {
        message: message,
        title: String(input.title || '').trim() || null,
        category: String(input.category || '').trim() || null,
        organizer: String(input.organizer || '').trim() || null,
        audience: String(input.audience || '').trim() || null,
        source_channel: String(input.source_channel || 'Manual'),
        source_reference: String(input.source_reference || '').trim() || null,
        source_published_at: String(input.source_published_at || '').trim() || null,
        event_label: String(input.event_label || '').trim() || null,
        event_start_at: normalizeDateTime(input.event_start_at),
        event_end_at: normalizeDateTime(input.event_end_at),
        event_mode: String(input.event_mode || '').trim() || null,
        registration_url: String(input.registration_url || '').trim() || null,
        contact_info: String(input.contact_info || '').trim() || null
      }
    });
    await loadDashboard();
  }

  async function createScheduleChange(input) {
    input = input || {};
    if (!String(input.title || '').trim() || !String(input.message || '').trim()) {
      throw new Error('Add a headline and details for the schedule change.');
    }
    if (!input.effective_from) throw new Error('Choose the date this change starts.');
    var payload = {};
    Object.keys(input).forEach(function (key) {
      var value = input[key];
      payload[key] = typeof value === 'string' && !value.trim() ? null : value;
    });
    await request('/admin/schedule-changes', { method: 'POST', body: payload });
    await loadDashboard();
  }

  async function deactivateScheduleChange(changeId) {
    await request('/admin/schedule-changes/' + encodeURIComponent(changeId), { method: 'DELETE' });
    await loadDashboard();
  }

  async function createMissingThing(input) {
    input = input || {};
    var itemName = String(input.item_name || '').trim();
    var description = String(input.description || '').trim();
    var locationText = String(input.location || '').trim();
    if (!itemName || !description || !locationText) {
      throw new Error('Add the item name, description and location.');
    }
    await request('/missing-things', {
      method: 'POST',
      body: {
        item_type: input.item_type === 'Found' ? 'Found' : 'Lost',
        item_name: itemName,
        category: String(input.category || '').trim() || null,
        description: description,
        location: locationText,
        item_date: String(input.item_date || '').trim() || null,
        time_note: String(input.time_note || '').trim() || null,
        contact_instructions: String(input.contact_instructions || '').trim() || null
      }
    });
    var statusFilter = document.getElementById('missing-status-filter');
    var kindFilter = document.getElementById('missing-kind-filter');
    var search = document.getElementById('missing-query');
    if (statusFilter) statusFilter.value = 'Open';
    if (kindFilter) kindFilter.value = 'All';
    if (search) search.value = '';
    await loadDashboard();
  }

  async function updateMissingThingStatus(id, nextStatus) {
    await request('/missing-things/' + encodeURIComponent(id) + '/status', {
      method: 'PATCH',
      body: { status: nextStatus }
    });
    await loadDashboard();
  }

  async function createEvent(input) {
    var name = String(input.name || '').trim();
    if (!name) throw new Error('Please enter an event name.');
    await request('/events', {
      method: 'POST',
      body: {
        name: name,
        club_name: String(input.club_name || '').trim() || null,
        event_date: normalizeDate(input.event_date),
        time: String(input.time || '').trim() || null,
        duration_minutes: Number(input.duration_minutes || 60),
        room: String(input.room || '').trim() || null
      }
    });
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
    openMaterial: openMaterial,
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
    loadMissingThings: loadMissingThings,
    createTask: createTask,
    postAnnouncement: postAnnouncement,
    createScheduleChange: createScheduleChange,
    createMissingThing: createMissingThing,
    createEvent: createEvent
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
      var publishTimetableImport = event.target.closest('#timetable-import-apply');
      if (publishTimetableImport) {
        try {
          publishTimetableImport.disabled = true;
          await applyTimetableImport();
        } catch (err) {
          publishTimetableImport.disabled = false;
          showPanelError('d-timetable-import-preview', err.message);
        }
        return;
      }
      var scheduleChangeButton = event.target.closest('[data-deactivate-schedule-change]');
      if (scheduleChangeButton) {
        try {
          scheduleChangeButton.disabled = true;
          await deactivateScheduleChange(scheduleChangeButton.dataset.deactivateScheduleChange);
        } catch (err) {
          scheduleChangeButton.disabled = false;
          showPanelError('d-admin-schedule-changes', err.message);
        }
        return;
      }
      var missingStatusButton = event.target.closest('#d-missing [data-missing-id]');
      if (missingStatusButton) {
        try {
          missingStatusButton.disabled = true;
          await updateMissingThingStatus(missingStatusButton.dataset.missingId, missingStatusButton.dataset.nextStatus);
        } catch (err) {
          missingStatusButton.disabled = false;
          showPanelError('d-missing', err.message);
        }
        return;
      }
      var eventDelete = event.target.closest('#d-events [data-delete-event-id]');
      if (eventDelete) {
        try {
          eventDelete.disabled = true;
          await request('/events/' + encodeURIComponent(eventDelete.dataset.deleteEventId), { method: 'DELETE' });
          await loadDashboard();
        } catch (err) {
          showPanelError('d-events', err.message);
        }
        return;
      }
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
      if (!form || (form.id !== 't-form' && form.id !== 'a-post' && form.id !== 'event-form' && form.id !== 'missing-form' && form.id !== 'schedule-change-form' && form.id !== 'timetable-import-form')) return;
      event.preventDefault();
      var submit = form.querySelector('[type="submit"]');
      if (submit) submit.disabled = true;
      try {
        if (form.id === 't-form') {
          await createTask({ name: form.elements.t.value, due_date: form.elements.d.value });
        } else if (form.id === 'a-post') {
          await postAnnouncement({
            title: form.elements.title.value,
            message: form.elements.m.value,
            category: form.elements.category.value,
            source_channel: form.elements.source_channel.value,
            organizer: form.elements.organizer.value,
            audience: form.elements.audience.value,
            source_reference: form.elements.source_reference.value,
            source_published_at: form.elements.source_published_at.value,
            event_label: form.elements.event_label.value,
            event_start_at: form.elements.event_start_at.value,
            event_end_at: form.elements.event_end_at.value,
            event_mode: form.elements.event_mode.value,
            registration_url: form.elements.registration_url.value,
            contact_info: form.elements.contact_info.value
          });
        } else if (form.id === 'missing-form') {
          await createMissingThing({
            item_type: form.elements.item_type.value,
            item_name: form.elements.item_name.value,
            category: form.elements.category.value,
            description: form.elements.description.value,
            location: form.elements.location.value,
            item_date: form.elements.item_date.value,
            time_note: form.elements.time_note.value,
            contact_instructions: form.elements.contact_instructions.value
          });
        } else if (form.id === 'schedule-change-form') {
          var changeFields = [
            'title', 'message', 'change_type', 'effective_from', 'effective_to', 'campus', 'academic_year', 'term',
            'branch', 'division', 'lab_batch', 'language_group', 'subject', 'subject_code', 'slot_type', 'old_start_time',
            'start_time', 'end_time', 'old_room', 'room', 'mode', 'source_channel', 'source_reference', 'source_published_at'
          ];
          var scheduleChange = {};
          changeFields.forEach(function (name) { scheduleChange[name] = form.elements[name].value; });
          await createScheduleChange(scheduleChange);
        } else if (form.id === 'timetable-import-form') {
          activeTimetablePreview = null;
          await previewTimetableImport(form);
        } else {
          await createEvent({
            name: form.elements.name.value,
            club_name: form.elements.club_name.value,
            event_date: form.elements.event_date.value,
            time: form.elements.time.value,
            duration_minutes: form.elements.duration_minutes.value,
            room: form.elements.room.value
          });
        }
        if (form.id !== 'timetable-import-form') form.reset();
      } catch (err) {
        showPanelError(form.id === 't-form' ? 'd-tasks' : form.id === 'a-post' ? 'd-announcements' : form.id === 'missing-form' ? 'd-missing' : form.id === 'schedule-change-form' ? 'd-admin-schedule-changes' : form.id === 'timetable-import-form' ? 'd-timetable-import-preview' : 'd-events', err.message);
      } finally {
        if (submit) submit.disabled = false;
      }
    });

    document.addEventListener('change', function (event) {
      var id = event.target && event.target.id;
      if (id === 'timetable-import-file' || (
        event.target && event.target.form && event.target.form.id === 'timetable-import-form' && event.target.name === 'replace'
      )) {
        activeTimetablePreview = null;
        var previewHost = document.getElementById('d-timetable-import-preview');
        if (previewHost) previewHost.replaceChildren();
        return;
      }
      if (id === 'missing-kind-filter' || id === 'missing-status-filter') {
        loadMissingThings();
        return;
      }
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

    document.addEventListener('input', function (event) {
      if (!event.target || event.target.id !== 'missing-query') return;
      window.clearTimeout(missingSearchTimer);
      missingSearchTimer = window.setTimeout(loadMissingThings, 220);
    });

    document.addEventListener('click', function (event) {
      var view = event.target.closest && event.target.closest('[data-tt-view]');
      if (!view) return;
      timetableView = view.getAttribute('data-tt-view');
      window.CS_TIMETABLE_VIEW = timetableView;
      document.querySelectorAll('[data-tt-view]').forEach(function (button) {
        button.setAttribute('aria-pressed', String(button === view));
      });
      fetchTimetable();
    });

    validateSession();
  });
})();
