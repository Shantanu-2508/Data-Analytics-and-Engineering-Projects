(function () {
  var body = document.getElementById('d-body');
  var navNames = ['today', 'timetable', 'tasks', 'events', 'spaces', 'community', 'study', 'materials', 'settings', 'missing'];
  var connectDays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  var connectGroups = [];
  var lastRenderedRoute = '';
  var timetableDays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  var focusTimes = [30, 45, 60];
  var teacherSearchTimer = null;
  var teacherSearchSequence = 0;
  var connectCompareSequence = 0;
  var studySyllabusCatalog = null;
  var studyMaterialResources = [];
  var examDriveResources = [];
  var opportunityResources = [];
  var programReferenceResources = [];
  var materialResourceById = Object.create(null);
  var scholarshipCatalog = null;
  var selectedStudyCourseCode = '';
  var activeStudyMaterialTab = 'overview';
  var pulseLoadSequence = 0;
  var reminderAudioContext = null;
  var activeLectureReminder = null;
  var lectureReminderQueue = [];
  var reminderDataCacheKey = '';
  var reminderDataFetchedAt = 0;
  var reminderDataRetryAt = 0;
  var reminderDataRetryKey = '';
  var reminderDataRequest = null;
  var reminderDataRequestKey = '';
  var reminderTypes = ['Lecture', 'Lab', 'Tutorial'];
  var reminderTypeLeads = ['default', 'off', '5', '10', '15', '30'];
  var studyMaterialTabs = [
    { id: 'overview', label: 'Overview' },
    { id: 'syllabus', label: 'Syllabus' },
    { id: 'practice', label: 'Practicals & assignments' },
    { id: 'notes', label: 'Notes' },
    { id: 'question_bank', label: 'Question banks' },
    { id: 'reading', label: 'Reading list' }
  ];

  function escapeHtml(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (char) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char];
    });
  }

  function currentRoute() {
    var match = location.hash.match(/^#app\/([a-z-]+)/);
    return match ? match[1] : 'today';
  }

  function dateStamp() {
    return new Intl.DateTimeFormat(undefined, { weekday: 'long', day: 'numeric', month: 'long' }).format(new Date());
  }

  function localDateISO() {
    var now = new Date();
    return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  }

  function greeting() {
    var hour = new Date().getHours();
    return hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';
  }

  function pageTop(kicker, title, note) {
    return '<header class="page-heading"><p class="page-kicker">' + kicker + '</p><h1>' + title + '</h1>' +
      (note ? '<p class="page-lead">' + note + '</p>' : '') + '</header>';
  }

  function controlsMarkup() {
    var view = window.CS_TIMETABLE_VIEW || 'today';
    return '<div class="timetable-controls" id="tt-controls">' +
      '<div class="cohort-fields">' +
      '<label>Branch<select id="tt-branch" aria-label="Branch"></select></label>' +
      '<label>Division<select id="tt-division" aria-label="Division"></select></label>' +
      '<label id="tt-batch-wrap" hidden>Lab batch<select id="tt-batch" aria-label="Lab batch"></select></label>' +
      '<label id="tt-lang-wrap" hidden>Language group<select id="tt-lang" aria-label="Language group"></select></label>' +
      '</div><div class="view-switch" role="group" aria-label="Timetable view">' +
      '<button type="button" data-tt-view="today" aria-pressed="' + String(view === 'today') + '">Today</button>' +
      '<button type="button" data-tt-view="week" aria-pressed="' + String(view === 'week') + '">This week</button>' +
      '</div></div>';
  }

  function campusIllustration() {
    return '<svg class="campus-scene" viewBox="0 0 520 340" role="img" aria-label="Illustration of a sunny campus courtyard">' +
      '<rect width="520" height="340" rx="18" fill="#e7d8b7"/><circle cx="405" cy="76" r="42" fill="#ef9b55"/>' +
      '<path d="M0 238 112 149l92 73 94-100 112 94 110-65v189H0Z" fill="#9bb69b"/>' +
      '<path d="M0 263 112 183l90 66 96-96 108 88 114-64v163H0Z" fill="#4f806b"/>' +
      '<path d="M136 190h103v129H136z" fill="#f6eee0"/><path d="M115 193 188 131l75 62Z" fill="#bd724e"/>' +
      '<path d="M155 223h23v31h-23zm42 0h23v31h-23zm-42 52h23v44h-23zm42 0h23v44h-23z" fill="#d0dfc8"/>' +
      '<path d="M0 300c95-37 165-20 243 9 99 37 178 13 277-15v46H0Z" fill="#e7b46d"/>' +
      '<path d="M57 270c-16-33-12-57 8-75 24 18 28 43 12 75m-16 1c-26-18-34-40-24-66 28 9 39 29 34 57m-11 7 1 61" fill="#385e4e" stroke="#385e4e" stroke-width="5" stroke-linecap="round"/>' +
      '<path d="M335 255c-14-28-10-49 7-64 21 16 24 37 10 64m-13 3 1 63" fill="#385e4e" stroke="#385e4e" stroke-width="5" stroke-linecap="round"/>' +
      '<path d="M292 319c-2-30 8-44 25-44s26 14 23 44" fill="#db7b5b"/><circle cx="317" cy="266" r="12" fill="#66483b"/>' +
      '<path d="M379 319c-2-24 6-36 21-36s23 12 21 36" fill="#e6c758"/><circle cx="400" cy="278" r="10" fill="#66483b"/>' +
      '</svg>';
  }

  function dayControls() {
    return '<div class="weekday-rail" aria-label="Open the weekly timetable">' +
      '<span>WEEK AHEAD</span><a href="#app/timetable">Mon</a><a href="#app/timetable">Tue</a>' +
      '<a href="#app/timetable">Wed</a><a href="#app/timetable">Thu</a><a href="#app/timetable">Fri</a>' +
      '<a href="#app/timetable">Sat</a><a class="weekday-all" href="#app/timetable">Open week →</a></div>';
  }

  function todayPage(user) {
    return '<div class="page-enter">' +
      '<section class="welcome-band"><div><p class="page-kicker">' + dateStamp() + '</p>' +
      '<h1>Your campus day, at a glance.</h1>' +
      '<p>Classes, tasks and campus updates in one place.</p><a class="text-link" href="#app/timetable">View timetable <span aria-hidden="true">→</span></a></div></section>' +
      '<div class="today-columns"><section class="paper-panel next-panel"><div class="panel-heading">' +
      '<div><p class="page-kicker">THE NEXT STOP</p><h2>Your day, in rhythm</h2></div><span class="sun-mark" aria-hidden="true">✳</span></div>' +
      '<div class="next-class" id="today-next" role="status" aria-live="polite"><span class="loading-mark" aria-hidden="true">···</span><p>Finding your next class…</p></div>' +
      '<div class="section-divider"></div><div class="panel-heading compact"><div><p class="page-kicker">TODAY</p><h3>Classes and gaps</h3></div>' +
      '<a class="text-link" href="#app/timetable">Full timetable →</a></div>' +
      controlsMarkup() + '<div class="schedule-list" id="d-timetable" aria-live="polite"><div class="res empty">Loading your timetable…</div></div></section>' +
      '<aside class="today-side"><section class="note-panel task-panel"><div class="panel-heading compact"><div><p class="page-kicker">SMALL WINS</p>' +
      '<h2>Your tasks</h2></div><a class="text-link" href="#app/tasks">Open list →</a></div><div class="schedule-list" id="d-tasks" aria-live="polite"><div class="res empty">Loading your tasks…</div></div></section>' +
      '<section class="note-panel notice-panel"><div class="panel-heading compact"><div><p class="page-kicker">FROM YOUR CAMPUS</p><h2>Latest notices</h2></div>' +
      '<a class="text-link" href="#app/community">All notices →</a></div><div class="schedule-list" id="d-announcements" aria-live="polite"><div class="res empty">Loading notices…</div></div></section>' +
      '</aside></div>' +
      '<section class="card2 feature-browser"><div class="panel-heading compact"><div><p class="page-kicker">YOUR CAMPUS TOOLBOX</p><h2>CampusSync features</h2></div>' +
      '<a class="text-link" href="#app/more">See all tools →</a></div><div class="feature-hub">' +
      featureTile('Timetable', 'Classes, rooms and the week ahead.', 'Available', 'ready', 'timetable') +
      featureTile('Empty classrooms', 'Room finder by campus, date and time.', 'Needs room data', 'planned', 'spaces') +
      featureTile('Bro Connect', 'Compare schedules and find a shared hour.', 'Beta', 'ready', 'connect') +
      featureTile('Find a teacher', 'Search teachers and subjects in imported schedules.', 'Beta', 'ready', 'teachers') +
      featureTile('Missing Things', 'Report lost or found belongings around campus.', 'New', 'ready', 'missing') +
      featureTile('Forum', 'Campus notices are here; forum threads are coming later.', 'Coming soon', 'planned', 'community') +
      featureTile('Study planner', 'Plan study blocks around your classes.', 'Beta', 'ready', 'study') +
      featureTile('Study materials', 'Find notes, slides, question banks, practicals and syllabi.', 'New', 'ready', 'materials') +
      featureTile('Scholarships', 'Browse government and non-government schemes.', 'New', 'ready', 'opportunities') +
      featureTile('Reminder Ranger', 'Set browser reminders for your lectures.', 'Beta', 'ready', 'settings') +
      featureTile('Campus events', 'Keep meetups and campus dates on your calendar.', 'Available', 'ready', 'events') +
      '</div></section>' + dayControls() + '</div>';
  }

  function featureTile(title, description, state, stateClass, route) {
    return '<a class="feature-tile feature-link-tile" href="#app/' + route + '"><div><b>' + title + '</b><span class="feature-state ' + stateClass + '">' + state + '</span></div>' +
      '<p>' + description + '</p><small>Open ' + title + ' →</small></a>';
  }

  function timetablePage() {
    return '<div class="page-enter">' + pageTop('YOUR WEEK, AT A GLANCE', 'Timetable', 'Pick a cohort and switch between today and the week.') +
      '<section class="schedule-changes-panel" aria-labelledby="schedule-changes-title"><div class="panel-heading compact"><div><p class="page-kicker">DATED UPDATES</p><h2 id="schedule-changes-title">Schedule changes</h2></div>' +
      '<span class="source-note">For your cohort · next 7 days</span></div>' +
      '<div class="schedule-change-list" id="d-schedule-changes" aria-live="polite"><div class="res empty">Loading schedule updates…</div></div></section>' +
      '<section class="paper-panel timetable-panel"><div class="panel-heading compact"><div><p class="page-kicker">SCHEDULE</p><h2>Make the week yours</h2></div>' +
      '<span class="source-note">Updated from your timetable feed</span></div>' + controlsMarkup() +
      '<div class="schedule-list" id="d-timetable" aria-live="polite"><div class="res empty">Loading your timetable…</div></div>' +
      '<p class="fine-print">Class details reflect the schedule data currently published for your cohort.</p></section></div>';
  }

  function tasksPage() {
    return '<div class="page-enter">' + pageTop('YOUR OWN LITTLE CHECKLIST', 'Tasks', 'Keep the next useful thing close. Tick a task when it is done.') +
      '<div class="task-layout"><section class="task-compose"><p class="page-kicker">ADD A TASK</p><h2>What needs a spot on your list?</h2>' +
      '<form class="m-form task-form" id="t-form" novalidate><label>Task<input name="t" placeholder="Finish the lab report" autocomplete="off" required></label>' +
      '<label>Due date<input name="d" type="date"></label><button class="btn primary" type="submit">Add to my list <span aria-hidden="true">＋</span></button></form>' +
      '<p class="fine-print">Your list is private to your account.</p></section><section class="paper-panel task-list-panel">' +
      '<div class="panel-heading compact"><div><p class="page-kicker">IN PROGRESS</p><h2>One thing at a time</h2></div></div>' +
      '<div class="schedule-list" id="d-tasks" aria-live="polite"><div class="res empty">Loading your tasks…</div></div></section></div></div>';
  }

  function spacesPage() {
    return '<div class="page-enter">' + pageTop('MAKE ROOM FOR THE GOOD STUFF', 'Empty classrooms', 'Choose a campus and time to find a room for an event or group study.') +
      '<section class="spaces-feature"><div class="spaces-illustration">' + campusIllustration() + '</div><div class="spaces-copy">' +
      '<p class="page-kicker">EMPTY CLASSROOMS</p><h2>Find a room that is actually free.</h2>' +
      '<p>The current timetable import covers a single cohort and has no verified room inventory, so it cannot safely tell you which rooms are empty yet.</p>' +
      '<div class="readiness-line"><span class="readiness-dot" aria-hidden="true"></span><span>Room availability is waiting on complete campus schedules.</span></div>' +
      '<a class="btn primary" href="#app/timetable">Check your own timetable</a></div></section>' +
      '<div class="tool-tabs"><a href="#app/spaces" aria-current="page">Empty rooms</a><a href="#app/teachers">Find a teacher</a><a href="#app/connect">Bro Connect</a></div>' +
      '<section class="data-note"><span class="note-symbol" aria-hidden="true">↗</span><div><h3>Built to be useful, not guessy.</h3>' +
      '<p>When complete room occupancy data is added, this page can show live openings by campus, date and time.</p></div></section></div>';
  }

  function connectPage() {
    return '<div class="page-enter">' + pageTop('MAKE THE GROUP CHAT HAPPEN', 'Bro Connect', 'Compare class schedules and find a time that works for everyone.') +
      '<section class="connect-panel"><div class="connect-intro"><div class="orbit-art" aria-hidden="true"><span>◎</span><i></i><b></b></div><div>' +
      '<p class="page-kicker">FIND YOUR SHARED HOUR</p><h2>More time together, fewer “when are you free?” messages.</h2>' +
      '<p>Choose the timetable feeds for your group. Find one-hour windows that work for everyone or for a majority of the group.</p></div></div>' +
      '<div class="connect-self"><label><input type="checkbox" id="connect-include-self" checked><span><b>Include my timetable</b><small id="connect-self-label">Your saved cohort</small></span></label></div>' +
      '<div id="connect-people"><div class="connect-person"><label>Name (optional)<input type="text" data-person-name placeholder="e.g. Aryan" maxlength="60"></label>' +
      '<label>Timetable<select data-connect-group><option value="">Loading available cohorts…</option></select></label></div></div>' +
      '<p class="connect-roster-status" id="connect-count" role="status" aria-live="polite">0 of 30 participants selected</p>' +
      '<div class="connect-actions"><button class="quiet-button" type="button" id="connect-add-person">＋ Add another person</button>' +
      '<button class="btn primary" type="button" id="connect-compare">Compare schedules</button><button class="quiet-button" type="button" id="connect-print" hidden>Print / save as PDF</button></div>' +
      '<div id="connect-results" class="connect-results" aria-live="polite"><p class="res empty">Loading timetable groups…</p></div>' +
      '<p class="fine-print">Compares published weekly classes in one-hour windows from 8:00 AM to 8:00 PM. Dated changes and holidays are not included. Peer names and results stay in this browser; only selected cohort schedules are fetched.</p></section>' +
      '<div class="tool-tabs"><a href="#app/spaces">Empty rooms</a><a href="#app/teachers">Find a teacher</a><a href="#app/connect" aria-current="page">Bro Connect</a></div>' +
      '</div>';
  }

  function teachersPage() {
    return '<div class="page-enter">' + pageTop('FIND THE RIGHT PERSON', 'Find a teacher', 'Look up the teacher named in your timetable and see the next class details we know.') +
      '<section class="paper-panel teacher-panel"><p class="teacher-cohort" id="teacher-cohort"></p><div class="teacher-search"><label for="teacher-query">Search your timetable by teacher or subject</label>' +
      '<input id="teacher-query" type="search" placeholder="Type at least two letters" autocomplete="off"></div>' +
      '<div id="teacher-results" class="schedule-list" aria-live="polite"><p class="res empty">Type at least two letters to search imported timetable data.</p></div>' +
      '<p class="fine-print">Results use your saved cohort timetable, not a campus-wide faculty directory. Check the official timetable if the source is old or a room is missing.</p></section>' +
      '<div class="tool-tabs"><a href="#app/spaces">Empty rooms</a><a href="#app/teachers" aria-current="page">Find a teacher</a><a href="#app/connect">Bro Connect</a></div></div>';
  }

  function eventsPage(user) {
    return '<div class="page-enter">' + pageTop('A LITTLE SOMETHING TO LOOK FORWARD TO', 'Campus events', 'Keep club meetups and campus dates close to the rest of your week.') +
      '<div class="events-layout"><section class="event-compose"><p class="page-kicker">ADD TO YOUR CALENDAR</p><h2>Put a good thing on the list.</h2>' +
      '<form class="m-form event-form" id="event-form" novalidate><label>Event name<input name="name" maxlength="200" placeholder="Robotics club meetup" required></label>' +
      '<label>Club or host <span class="optional-label">optional</span><input name="club_name" maxlength="160" placeholder="Robotics Club"></label>' +
      '<div class="event-fields"><label>Date<input name="event_date" type="date"></label><label>Time<input name="time" type="time"></label></div>' +
      '<div class="event-fields"><label>Duration<select name="duration_minutes"><option value="60">1 hour</option><option value="90">1.5 hours</option><option value="120">2 hours</option><option value="180">3 hours</option></select></label>' +
      '<label>Room or place<input name="room" maxlength="120" placeholder="Auditorium"></label></div>' +
      '<button class="btn primary" type="submit">Add event <span aria-hidden="true">＋</span></button></form>' +
      '<p class="fine-print">' + (user.role === 'Admin' ? 'Admin events are shared with everyone.' : 'Your event is saved to your account.') + '</p></section>' +
      '<section class="paper-panel event-list-panel"><div class="panel-heading compact"><div><p class="page-kicker">ON THE CALENDAR</p><h2>Coming up</h2></div></div>' +
      '<div id="d-events" class="event-list" aria-live="polite"><p class="res empty">Loading events…</p></div></section></div></div>';
  }

  function missingThingsPage() {
    return '<div class="page-enter">' + pageTop('LOST SOMETHING? FOUND SOMETHING?', 'Missing Things', 'A shared campus Lost & Found board. Post a clear description so the right person can recognize it.') +
      '<div class="missing-layout"><section class="missing-compose"><p class="page-kicker">ADD A REPORT</p><h2>Help it find its way back.</h2>' +
      '<form class="m-form missing-form" id="missing-form" novalidate>' +
      '<div class="missing-form-pair"><label>Report type<select name="item_type"><option>Lost</option><option>Found</option></select></label>' +
      '<label>Category<select name="category"><option value="">Choose a category</option><option>Electronics</option><option>ID or card</option><option>Bag</option><option>Clothing</option><option>Book or notes</option><option>Keys</option><option>Other</option></select></label></div>' +
      '<label>Item name<input name="item_name" maxlength="160" placeholder="e.g. Blue water bottle" required></label>' +
      '<label>Description<textarea name="description" maxlength="1000" rows="3" placeholder="Color, brand, case, or other identifying details" required></textarea></label>' +
      '<label>Where was it lost or found?<input name="location" maxlength="180" placeholder="Building, floor, room or nearby landmark" required></label>' +
      '<div class="missing-form-pair"><label>Date<input name="item_date" type="date"></label><label>Approximate time<input name="time_note" maxlength="80" placeholder="Around 2 pm"></label></div>' +
      '<label>Safe return instructions <span class="optional-label">optional</span><textarea name="contact_instructions" maxlength="240" rows="2" placeholder="For example: leave with the library desk"></textarea></label>' +
      '<p class="fine-print">Reports are visible to signed-in users. Do not include personal phone numbers, email addresses, or sensitive ID details.</p>' +
      '<button class="btn primary" type="submit">Post report <span aria-hidden="true">＋</span></button></form></section>' +
      '<section class="paper-panel missing-list-panel"><div class="panel-heading compact"><div><p class="page-kicker">CAMPUS LOST & FOUND</p><h2>Recent reports</h2></div></div>' +
      '<div class="missing-filters"><label for="missing-query">Search reports</label><input id="missing-query" type="search" maxlength="80" placeholder="Item, detail or location">' +
      '<div class="missing-filter-pair"><label>Type<select id="missing-kind-filter"><option value="All">Lost and found</option><option value="Lost">Lost</option><option value="Found">Found</option></select></label>' +
      '<label>Status<select id="missing-status-filter"><option value="Open">Open reports</option><option value="Resolved">Resolved</option><option value="All">All reports</option></select></label></div></div>' +
      '<div id="d-missing" class="missing-list" aria-live="polite"><p class="res empty">Loading reports…</p></div></section></div>' +
      '<p class="fine-print">For valuable or sensitive items, use your campus security office or official lost-property desk.</p></div>';
  }

  function communityPage(user) {
    var canPost = user.role !== 'Student';
    var canManageSchedule = user.role === 'Admin';
    return '<div class="page-enter">' + pageTop('NOTES FROM YOUR CAMPUS', 'Forum', 'Read campus updates here. Student forum threads and replies are not connected yet.') +
      '<div class="community-layout"><section class="notice-stream"><div class="panel-heading compact"><div><p class="page-kicker">CAMPUS NOTICES</p><h2>Recent updates</h2></div>' +
      '<span class="source-note">From your account feed</span></div>' +
      (canPost ? '<form class="m-form announcement-form" id="a-post" novalidate>' +
      '<label>Headline<input name="title" maxlength="200" placeholder="CyberCell VIT recruitment is live"></label>' +
      '<label>Announcement<textarea name="m" maxlength="2000" rows="4" placeholder="Write a clear summary for students" required></textarea></label>' +
      '<div class="announcement-form-pair"><label>Category<select name="category"><option value="Campus update">Campus update</option><option value="Academics">Academics</option><option value="Club recruitment">Club recruitment</option><option value="Event">Event</option><option value="Exam">Exam</option><option value="Timetable">Timetable</option></select></label>' +
      '<label>Source<select name="source_channel"><option>Manual</option><option>WhatsApp</option><option>Email</option><option>PDF</option></select></label></div>' +
      '<details class="announcement-more"><summary>Add event and registration details</summary><div class="announcement-form-grid">' +
      '<label>Organizer<input name="organizer" maxlength="160" placeholder="Club or department"></label><label>Audience<input name="audience" maxlength="160" placeholder="Who should see this?"></label>' +
      '<label>Source date<input name="source_published_at" type="date"></label><label>Event label<input name="event_label" maxlength="160" placeholder="Tech recruitment CTF"></label>' +
      '<label class="announcement-wide">Mode<input name="event_mode" maxlength="60" placeholder="Online or campus"></label>' +
      '<label class="announcement-wide">Source reference<input name="source_reference" maxlength="300" placeholder="WhatsApp message, email subject or PDF title"></label>' +
      '<label>Starts<input name="event_start_at" type="datetime-local"></label><label>Ends<input name="event_end_at" type="datetime-local"></label>' +
      '<label class="announcement-wide">Registration link<input name="registration_url" type="url" maxlength="500" placeholder="https://…"></label>' +
      '<label class="announcement-wide">Contact details<input name="contact_info" maxlength="300" placeholder="Email or phone for questions"></label></div></details>' +
      '<button class="btn primary" type="submit">Post announcement</button></form>' : '') +
      (canManageSchedule ? '<section class="admin-schedule-changes"><div class="panel-heading compact"><div><p class="page-kicker">TIMETABLE ADMIN</p><h2>Publish a dated schedule change</h2></div></div>' +
      '<p class="fine-print">These dated notices stay separate from the recurring timetable. Add only changes confirmed by a campus source. For a class-specific change, include its class type, previous start time or previous room.</p>' +
      '<form class="m-form schedule-change-form" id="schedule-change-form" novalidate>' +
      '<label>Headline<input name="title" maxlength="200" placeholder="Room changed for Linear Algebra" required></label>' +
      '<label>Details<textarea name="message" maxlength="2000" rows="3" placeholder="What changed and what should students do?" required></textarea></label>' +
      '<div class="announcement-form-pair"><label>Change type<select name="change_type"><option value="Cancellation">Class cancelled</option><option value="RoomChange">Room change</option><option value="TimeChange">Time change</option><option value="OnlineSession">Online session</option><option value="Holiday">Holiday / campus closure</option><option value="SpecialSchedule">Special schedule</option></select></label>' +
      '<label>Source<select name="source_channel"><option>Manual</option><option>WhatsApp</option><option>Email</option><option>PDF</option></select></label></div>' +
      '<div class="announcement-form-pair"><label>Applies from<input name="effective_from" type="date" required></label><label>Through <span class="optional-label">same day if blank</span><input name="effective_to" type="date"></label></div>' +
      '<details class="announcement-more"><summary>Target a cohort and add class details</summary><div class="announcement-form-grid">' +
      '<label>Campus<input name="campus" maxlength="80" placeholder="Kondhwa Campus; blank means any campus"></label>' +
      '<label>Academic year<input name="academic_year" maxlength="16" placeholder="2026-27"></label>' +
      '<label>Term<input name="term" maxlength="16" placeholder="Fall"></label><label>Branch<input name="branch" maxlength="16" placeholder="CSDS"></label>' +
      '<label>Division<input name="division" maxlength="16" placeholder="C"></label><label>Lab batch<input name="lab_batch" maxlength="16" placeholder="B1"></label>' +
      '<label>Language group<input name="language_group" maxlength="16" placeholder="Optional group"></label><label>Course code<input name="subject_code" maxlength="40" placeholder="ES26101"></label>' +
      '<label class="announcement-wide">Subject<input name="subject" maxlength="200" placeholder="Linear Algebra"></label>' +
      '<label>Class type<input name="slot_type" maxlength="40" placeholder="Lecture or lab"></label><label>Previous room<input name="old_room" maxlength="120"></label>' +
      '<label>New room<input name="room" maxlength="120" placeholder="Required for room changes"></label><label>Previous start<input name="old_start_time" type="time"></label>' +
      '<label>New start<input name="start_time" type="time"></label><label>New end<input name="end_time" type="time"></label>' +
      '<label class="announcement-wide">Online mode / meeting details<input name="mode" maxlength="80" placeholder="Online, Teams, Zoom…"></label>' +
      '<label>Source date<input name="source_published_at" type="date"></label><label class="announcement-wide">Source reference<input name="source_reference" maxlength="300" placeholder="Email subject, WhatsApp post or PDF title"></label></div></details>' +
      '<button class="btn primary" type="submit">Publish schedule change</button></form>' +
      '<div class="schedule-list admin-schedule-change-list" id="d-admin-schedule-changes" aria-live="polite"><div class="res empty">Loading published changes…</div></div></section>' : '') +
      (canManageSchedule ? '<section class="admin-timetable-import"><div class="panel-heading compact"><div><p class="page-kicker">TIMETABLE DATA</p><h2>Review and import a timetable PDF</h2></div></div>' +
      '<p class="fine-print">The PDF is parsed on the server. Review the cohort and row preview before publishing; previews expire after 20 minutes.</p>' +
      '<form class="m-form timetable-import-form" id="timetable-import-form" novalidate>' +
      '<label>Timetable PDF<input id="timetable-import-file" name="file" type="file" accept="application/pdf,.pdf" required></label>' +
      '<label class="import-replace-option"><input name="replace" type="checkbox"><span>Replace existing rows for the same year, term, branch and division</span></label>' +
      '<p class="fine-print">Replacement deletes every existing row in each matched cohort before adding this PDF. Leave this unchecked to merge and update matching classes.</p>' +
      '<button class="btn primary" type="submit">Preview import</button></form>' +
      '<div class="timetable-import-preview" id="d-timetable-import-preview" aria-live="polite"></div>' +
      '<div class="schedule-list timetable-import-history" id="d-timetable-import-history" aria-live="polite"><p class="res empty">Loading import history…</p></div></section>' : '') +
      '<div class="schedule-list" id="d-announcements" aria-live="polite"><div class="res empty">Loading campus notices…</div></div></section>' +
      '<aside class="forum-note"><span class="note-symbol" aria-hidden="true">✳</span><p class="page-kicker">THE STUDENT FORUM</p><h2>A place to ask the small questions.</h2>' +
      '<p>Forum threads, replies and moderation are not connected to this backend yet. The design keeps a place ready for them without showing pretend posts.</p>' +
      '<a class="text-link" href="#app/more">See what else is here →</a></aside></div></div>';
  }

  function studyPage() {
    return '<div class="page-enter">' + pageTop('A STEADY PLAN BEATS A PANIC NIGHT', 'Study planner', 'Make a small plan around your week. Suggestions are local and rule-based.') +
      '<div class="study-layout"><section class="study-compose"><p class="page-kicker">SET A FOCUS</p><h2>What would you like to move forward?</h2>' +
      '<form class="m-form study-form" id="study-form"><label>Topic or subject<input id="study-topic" maxlength="120" placeholder="e.g. Linear algebra: eigenvalues" required></label>' +
      '<div class="study-fields"><label>Study date<input id="study-date" type="date" required></label><label>Start time <span class="optional-label">optional</span><input id="study-time" type="time"></label></div>' +
      '<label>Session length<select id="study-minutes"><option value="30">30 minutes</option><option value="45" selected>45 minutes</option><option value="60">60 minutes</option></select></label>' +
      '<button class="quiet-button study-suggest" type="button" id="study-suggest">Find a free time</button><p id="study-suggestion" class="fine-print" role="status">Suggestions check your imported classes and unfinished study blocks.</p>' +
      '<button class="btn primary" type="submit">Add a study block <span aria-hidden="true">＋</span></button></form>' +
      '<p class="fine-print">Your plan stays on this device. Add only what you can comfortably fit.</p></section>' +
      '<section class="paper-panel study-list-panel"><div class="panel-heading compact"><div><p class="page-kicker">YOUR PLAN</p><h2>One block at a time</h2></div>' +
      '<button class="quiet-button" type="button" id="study-clear">Clear completed</button></div><div id="study-plan" class="study-list" aria-live="polite"></div></section></div></div>';
  }

  function studyMaterialsPage() {
    return '<div class="page-enter">' + pageTop('COURSE CATALOG', 'Study materials', 'Browse course notes, lecture slides, question banks, assignments and syllabus details for FY B.Tech 2026–27.') +
      '<section class="study-library-summary"><div><p class="page-kicker">FY B.TECH · 2026–27</p><h2>Find what you need, by course.</h2><p id="study-material-meta">Loading the course catalog…</p></div>' +
      '<a class="quiet-button" href="#app/study">Open study planner <span aria-hidden="true">→</span></a></section>' +
      '<section class="study-program-reference"><div><p class="page-kicker">PROGRAM-WIDE REFERENCE</p><h2>Full FY B.Tech syllabus</h2><p>Open the complete source PDF alongside the course-by-course syllabus browser.</p></div>' +
      '<div id="study-program-reference-file" class="study-program-reference-file"><p class="res empty">Loading program syllabus PDF…</p></div></section>' +
      '<section class="study-library-panel"><div class="study-library-controls">' +
      '<label>Search courses and topics<input type="search" id="study-material-query" placeholder="Course, code or syllabus topic" autocomplete="off"></label>' +
      '<label>Semester<select id="study-semester-filter"><option value="all">All semesters</option><option value="1">Semester 1</option><option value="2">Semester 2</option></select></label>' +
      '<label>Course group<select id="study-module-filter"><option value="all">All groups</option></select></label>' +
      '<button class="quiet-button study-reset-filters" type="button" id="study-filter-reset">Reset filters</button>' +
      '</div><div class="study-browser-layout"><aside class="study-course-navigator" id="study-course-navigator" aria-label="Course list">' +
      '<div class="study-navigator-heading"><div><p class="page-kicker">COURSES</p><h2>Choose a course</h2><p id="study-course-count" role="status" aria-live="polite">Loading…</p></div><span class="study-navigator-hint">Select one to open</span></div>' +
      '<label class="study-mobile-course-picker">Choose a course<select id="study-mobile-course-select" aria-label="Choose a course"></select></label>' +
      '<div id="study-courses" class="study-course-list" aria-label="Matching courses"><p class="res empty">Loading course information…</p></div></aside>' +
      '<section id="study-course-detail" class="study-course-detail" aria-label="Selected course"><div class="study-detail-placeholder"><span class="loading-mark" aria-hidden="true">···</span><p>Loading your course library…</p></div></section></div></section>' +
      '<details id="study-program-outcomes" class="study-outcomes" hidden><summary>Program outcomes</summary><div class="study-outcome-list"></div></details>' +
      '<p class="fine-print">Course notes, lecture slides, question banks, assignments and practicals are grouped under their matching subject. Original source files remain available to open or download.</p></div>';
  }

  function appendStudyItems(container, items) {
    (items || []).forEach(function (item) {
      var text = String(item || '').trim();
      if (!text) return;
      var bullet = /^(?:●|•)\s*/.test(text);
      var numbered = /^\d+[.)]\s*/.test(text);
      if (bullet || numbered) {
        var listSelector = bullet ? ':scope > ul.study-detail-list:last-child' : ':scope > ol.study-detail-list:last-child';
        var list = container.querySelector(listSelector);
        if (!list) {
          list = document.createElement(bullet ? 'ul' : 'ol');
          list.className = 'study-detail-list';
          container.appendChild(list);
        }
        var li = document.createElement('li');
        li.textContent = text.replace(bullet ? /^(?:●|•)\s*/ : /^\d+[.)]\s*/, '');
        list.appendChild(li);
        return;
      }
      var paragraph = document.createElement('p');
      paragraph.textContent = text;
      container.appendChild(paragraph);
    });
  }

  function studyTabForSection(title) {
    if (/syllabus/i.test(title)) return 'syllabus';
    if (/practical|assignment|tutorial|project|activities/i.test(title)) return 'practice';
    if (/textbooks?|reference books/i.test(title)) return 'reading';
    return 'overview';
  }

  function studyTabForResource(resourceType) {
    if (resourceType === 'syllabus') return 'syllabus';
    if (resourceType === 'question_bank' || resourceType === 'past_papers') return 'question_bank';
    if (resourceType === 'practical_assignment' || resourceType === 'assignment') return 'practice';
    if (resourceType === 'lecture_slides' || resourceType === 'study_notes' || resourceType === 'supplementary_spreadsheet') return 'notes';
    return '';
  }

  function studyResourcesForTab(courseCode, tab) {
    return studyMaterialResources.filter(function (resource) {
      return resource.course_code === courseCode && studyTabForResource(resource.resource_type) === tab;
    });
  }

  function rememberMaterialResources(items) {
    (items || []).forEach(function (resource) { materialResourceById[resource.id] = resource; });
  }

  function materialTypeLabel(resourceType) {
    return ({
      syllabus: 'Syllabus', lecture_slides: 'Lecture slides', study_notes: 'Study notes',
      question_bank: 'Question bank', paper_pattern: 'Paper pattern', assignment: 'Assignment', practical_assignment: 'Practical set',
      exam_instructions: 'Exam guide', exam_schedule_source: 'Schedule source', past_papers: 'Past papers',
      assessment_notice: 'Assessment notice', program_syllabus: 'Program syllabus', scholarship_directory: 'Scholarship guide'
    })[resourceType] || 'Course file';
  }

  function materialSizeLabel(bytes) {
    var size = Number(bytes || 0);
    if (size < 1024) return size + ' B';
    if (size < 1024 * 1024) return (size / 1024).toFixed(size < 100 * 1024 ? 0 : 1) + ' KB';
    return (size / (1024 * 1024)).toFixed(size < 10 * 1024 * 1024 ? 1 : 0) + ' MB';
  }

  function makeMaterialCard(resource) {
    var card = document.createElement('article');
    card.className = 'study-resource-card';
    var heading = document.createElement('div');
    heading.className = 'study-resource-heading';
    var title = document.createElement('h4');
    title.textContent = resource.title;
    var badge = document.createElement('span');
    badge.className = 'study-resource-type';
    badge.textContent = materialTypeLabel(resource.resource_type);
    heading.append(title, badge);
    card.appendChild(heading);
    var meta = document.createElement('p');
    meta.className = 'study-resource-meta';
    var extension = resource.download_name ? resource.download_name.split('.').pop().toUpperCase() : (resource.mime_type || '').split('/').pop().toUpperCase();
    meta.textContent = [resource.unit ? 'Unit ' + resource.unit : '', extension, materialSizeLabel(resource.file_size)].filter(Boolean).join(' · ');
    card.appendChild(meta);
    if (resource.description) {
      var description = document.createElement('p');
      description.className = 'study-resource-description';
      description.textContent = resource.description;
      card.appendChild(description);
    }
    var actions = document.createElement('div');
    actions.className = 'study-resource-actions';
    if (resource.available_locally) {
      var open = document.createElement('button');
      open.type = 'button';
      open.className = 'quiet-button';
      open.dataset.materialId = resource.id;
      open.textContent = resource.mime_type === 'application/pdf' ? 'Open PDF' : 'Download file';
      actions.appendChild(open);
    } else if (resource.external_url || resource.source_url) {
      var source = document.createElement('a');
      source.className = 'quiet-button';
      source.href = resource.external_url || resource.source_url;
      source.target = '_blank';
      source.rel = 'noopener noreferrer';
      source.textContent = resource.external_url ? 'Open in Google Slides' : 'Open Drive folder';
      actions.appendChild(source);
    }
    card.appendChild(actions);
    return card;
  }

  function appendStudyResources(panel, resources, groupByUnit) {
    if (!resources.length) return;
    if (!groupByUnit) {
      var list = document.createElement('div');
      list.className = 'study-resource-list';
      resources.forEach(function (resource) { list.appendChild(makeMaterialCard(resource)); });
      panel.appendChild(list);
      return;
    }
    var groups = new Map();
    resources.forEach(function (resource) {
      var key = resource.unit ? 'Unit ' + resource.unit : materialTypeLabel(resource.resource_type);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(resource);
    });
    var wrapper = document.createElement('div');
    wrapper.className = 'study-resource-groups';
    Array.from(groups.entries()).forEach(function (entry, index) {
      var group = document.createElement('details');
      group.className = 'study-resource-group';
      if (index === 0) group.open = true;
      var summary = document.createElement('summary');
      var groupTitle = document.createElement('span');
      groupTitle.textContent = entry[0];
      var count = document.createElement('span');
      count.className = 'study-resource-group-count';
      count.textContent = String(entry[1].length);
      summary.append(groupTitle, count);
      var list = document.createElement('div');
      list.className = 'study-resource-list';
      entry[1].forEach(function (resource) { list.appendChild(makeMaterialCard(resource)); });
      group.append(summary, list);
      wrapper.appendChild(group);
    });
    panel.appendChild(wrapper);
  }

  function studySectionsForTab(course, tab) {
    return (course.sections || []).filter(function (section) {
      return studyTabForSection(section.title) === tab;
    });
  }

  function studyCourseSearchMatch(course, term) {
    var identity = (course.course_code + ' ' + course.course_name).toLowerCase();
    if (identity.includes(term)) return 'Course name or code';
    for (var i = 0; i < (course.sections || []).length; i += 1) {
      var section = course.sections[i];
      var haystack = (section.title + ' ' + (section.items || []).join(' ')).toLowerCase();
      if (haystack.includes(term)) return 'Matches ' + section.title;
    }
    var fileMatch = studyMaterialResources.find(function (resource) {
      return resource.course_code === course.course_code && (resource.title + ' ' + (resource.description || '') + ' ' + materialTypeLabel(resource.resource_type)).toLowerCase().includes(term);
    });
    if (fileMatch) return 'Matches ' + materialTypeLabel(fileMatch.resource_type);
    return '';
  }

  function selectedCourseFromHash() {
    var parts = location.hash.replace(/^#app\/materials\/?/, '').split('/').filter(Boolean);
    var code = '';
    try { code = parts[0] ? decodeURIComponent(parts[0]) : ''; } catch (error) {}
    return {
      code: code,
      tab: parts[1] || 'overview'
    };
  }

  function updateStudyMaterialHash(courseCode, tab) {
    var next = '#app/materials/' + encodeURIComponent(courseCode) + '/' + encodeURIComponent(tab);
    if (location.hash !== next) history.replaceState(null, '', next);
  }

  function renderStudyCourse(course, activeTab) {
    var detail = document.getElementById('study-course-detail');
    if (!detail) return;
    detail.setAttribute('aria-labelledby', 'study-selected-course-title');
    detail.replaceChildren();

    var header = document.createElement('header');
    header.className = 'study-detail-header';
    var heading = document.createElement('div');
    var code = document.createElement('p');
    code.className = 'page-kicker';
    code.textContent = 'SEMESTER ' + course.semester + ' · ' + course.course_code;
    var title = document.createElement('h2');
    title.id = 'study-selected-course-title';
    title.textContent = course.course_name;
    var status = document.createElement('p');
    status.className = 'study-detail-status';
    var courseFiles = studyMaterialResources.filter(function (resource) { return resource.course_code === course.course_code; });
    status.textContent = (course.details_available ? 'Syllabus detail' : 'Course structure') + (courseFiles.length ? ' · ' + courseFiles.length + ' source files' : '');
    heading.append(code, title, status);
    var back = document.createElement('a');
    back.className = 'study-back-link';
    back.href = '#study-course-navigator';
    back.textContent = '↑ Course list';
    header.append(heading, back);

    var facts = document.createElement('div');
    facts.className = 'study-course-facts';
    [
      Number(course.credits) === 1 ? '1 credit' : course.credits + ' credits',
      course.module,
      course.total_hours_per_week + ' hours per week',
      'Lectures ' + course.lecture_hours_per_week,
      'Practicals ' + course.practical_hours_per_week,
      'Tutorials ' + course.tutorial_hours_per_week
    ].filter(Boolean).forEach(function (value) {
      var fact = document.createElement('span');
      fact.textContent = value;
      facts.appendChild(fact);
    });
    detail.append(header, facts);

    if (course.choice_group) {
      var choice = document.createElement('p');
      choice.className = 'study-choice-note';
      choice.textContent = 'Language option listed in the source structure.';
      detail.appendChild(choice);
    }

    var tablist = document.createElement('div');
    tablist.className = 'study-material-tabs';
    tablist.setAttribute('role', 'tablist');
    tablist.setAttribute('aria-label', 'Course material sections');
    var panelId = 'study-material-panel';
    studyMaterialTabs.forEach(function (tab) {
      var sections = studySectionsForTab(course, tab.id);
      var resources = studyResourcesForTab(course.course_code, tab.id);
      var itemCount = sections.length + resources.length;
      var available = itemCount > 0;
      var button = document.createElement('button');
      button.type = 'button';
      button.id = 'study-tab-' + tab.id;
      button.className = 'study-material-tab';
      button.dataset.studyTab = tab.id;
      button.setAttribute('role', 'tab');
      button.setAttribute('aria-controls', panelId);
      button.setAttribute('aria-selected', String(activeTab === tab.id));
      button.tabIndex = activeTab === tab.id ? 0 : -1;
      if (activeTab === tab.id) button.classList.add('is-active');
      var label = document.createElement('span');
      label.textContent = tab.label;
      var count = document.createElement('span');
      count.className = 'study-tab-count' + (!available ? ' is-pending' : '');
      count.setAttribute('aria-hidden', 'true');
      count.textContent = available ? String(itemCount) : '—';
      button.setAttribute('aria-label', tab.label + (available ? ', ' + itemCount + ' items' : ', not included yet'));
      button.append(label, count);
      tablist.appendChild(button);
    });
    detail.appendChild(tablist);

    var panel = document.createElement('div');
    panel.id = panelId;
    panel.className = 'study-material-panel';
    panel.setAttribute('role', 'tabpanel');
    panel.setAttribute('tabindex', '0');
    panel.setAttribute('aria-labelledby', 'study-tab-' + activeTab);
    var activeLabel = studyMaterialTabs.find(function (tab) { return tab.id === activeTab; });
    var panelHeading = document.createElement('h3');
    panelHeading.className = 'study-material-panel-title';
    panelHeading.textContent = activeLabel ? activeLabel.label : 'Course overview';
    panel.appendChild(panelHeading);

    var sectionsForTab = studySectionsForTab(course, activeTab);
    var resourcesForTab = studyResourcesForTab(course.course_code, activeTab);
    if (!sectionsForTab.length && !resourcesForTab.length) {
      var empty = document.createElement('div');
      empty.className = 'study-material-empty';
      var emptyTitle = document.createElement('h4');
      var emptyCopy = document.createElement('p');
      if (activeTab === 'notes') {
        emptyTitle.textContent = 'Notes haven’t been added yet';
        emptyCopy.textContent = 'When lecture notes are provided, they will be organized here by course and topic.';
      } else if (activeTab === 'overview' && !course.details_available) {
        emptyTitle.textContent = 'Structure details only';
        emptyCopy.textContent = course.structure_note || 'The supplied PDF lists this course’s hours and credits, but does not include detailed syllabus pages.';
      } else {
        emptyTitle.textContent = 'No ' + (activeLabel ? activeLabel.label.toLowerCase() : 'materials') + ' listed';
        emptyCopy.textContent = 'This section was not included for this course in the supplied syllabus PDF.';
      }
      empty.append(emptyTitle, emptyCopy);
      panel.appendChild(empty);
    } else if (sectionsForTab.length) {
      var sectionGrid = document.createElement('div');
      sectionGrid.className = 'study-material-section-list';
      sectionsForTab.forEach(function (section) {
        var sectionPanel = document.createElement('section');
        sectionPanel.className = 'study-content-section';
        var sectionHeading = document.createElement('h4');
        sectionHeading.textContent = section.title;
        sectionPanel.appendChild(sectionHeading);
        appendStudyItems(sectionPanel, section.items);
        sectionGrid.appendChild(sectionPanel);
      });
      panel.appendChild(sectionGrid);
    }
    appendStudyResources(panel, resourcesForTab, true);
    var pages = course.source_pages || [];
    var source = document.createElement('p');
    source.className = 'study-source-pages';
    source.textContent = pages.length
      ? 'Syllabus source · pages ' + pages[0] + (pages.length > 1 ? '–' + pages[pages.length - 1] : '')
      : 'Source page not listed';
    panel.appendChild(source);
    detail.appendChild(panel);
  }

  function setSelectedStudyCourse(course, options) {
    if (!course) return;
    selectedStudyCourseCode = course.course_code;
    var list = document.getElementById('study-courses');
    if (list) {
      list.querySelectorAll('[data-course-code]').forEach(function (button) {
        var active = button.dataset.courseCode === selectedStudyCourseCode;
        button.classList.toggle('is-selected', active);
        button.setAttribute('aria-pressed', String(active));
      });
    }
    renderStudyCourse(course, activeStudyMaterialTab);
    if (!options || options.updateHash !== false) updateStudyMaterialHash(course.course_code, activeStudyMaterialTab);
  }

  function renderStudySyllabus(catalog) {
    var container = document.getElementById('study-courses');
    if (!container || !catalog) return;
    var search = (document.getElementById('study-material-query')?.value || '').trim().toLowerCase();
    var semester = document.getElementById('study-semester-filter')?.value || 'all';
    var module = document.getElementById('study-module-filter')?.value || 'all';
    var courses = (catalog.courses || []).filter(function (course) {
      var matchesSearch = !search || studyCourseSearchMatch(course, search);
      return matchesSearch &&
        (semester === 'all' || String(course.semester) === semester) &&
        (module === 'all' || course.module === module);
    });
    container.replaceChildren();
    var mobilePicker = document.getElementById('study-mobile-course-select');
    var count = document.getElementById('study-course-count');
    if (count) count.textContent = courses.length + ' of ' + catalog.course_count + ' courses';
    if (!courses.length) {
      var empty = document.createElement('p');
      empty.className = 'study-empty-results';
      empty.textContent = 'No matching courses. Try a shorter topic or reset the filters.';
      container.appendChild(empty);
      var detail = document.getElementById('study-course-detail');
      if (detail) {
        detail.removeAttribute('aria-labelledby');
        detail.replaceChildren();
        var hint = document.createElement('div');
        hint.className = 'study-detail-placeholder';
        hint.textContent = 'Choose a course from the list to browse its material.';
        detail.appendChild(hint);
      }
      if (mobilePicker) {
        var mobileEmptyOption = document.createElement('option');
        mobileEmptyOption.value = '';
        mobileEmptyOption.textContent = 'No matching courses';
        mobileEmptyOption.disabled = true;
        mobileEmptyOption.selected = true;
        mobilePicker.replaceChildren(mobileEmptyOption);
        mobilePicker.disabled = true;
      }
      return;
    }

    var query = (document.getElementById('study-material-query')?.value || '').trim().toLowerCase();
    courses.forEach(function (course) {
      var item = document.createElement('button');
      item.type = 'button';
      item.className = 'study-course-option' + (course.details_available ? '' : ' is-outline-only');
      item.dataset.courseCode = course.course_code;
      item.setAttribute('aria-pressed', 'false');
      var code = document.createElement('span');
      code.className = 'study-course-option-code';
      code.textContent = course.course_code;
      var title = document.createElement('span');
      title.className = 'study-course-option-name';
      title.textContent = course.course_name;
      var meta = document.createElement('span');
      meta.className = 'study-course-option-meta';
      meta.textContent = 'Sem ' + course.semester + ' · ' + course.module;
      item.append(code, title, meta);
      var match = query ? studyCourseSearchMatch(course, query) : '';
      if (query && match && match !== 'Course name or code') {
        var hint = document.createElement('span');
        hint.className = 'study-course-option-match';
        hint.textContent = match;
        item.appendChild(hint);
      }
      container.appendChild(item);
    });

    var selection = courses.find(function (course) { return course.course_code === selectedStudyCourseCode; });
    if (!selection) {
      var hashState = selectedCourseFromHash();
      selection = courses.find(function (course) { return course.course_code === hashState.code; }) || courses[0];
      if (hashState.tab && studyMaterialTabs.some(function (tab) { return tab.id === hashState.tab; })) {
        activeStudyMaterialTab = hashState.tab;
      }
    }
    if (mobilePicker) {
      mobilePicker.replaceChildren();
      mobilePicker.disabled = false;
      courses.forEach(function (course) {
        var option = document.createElement('option');
        option.value = course.course_code;
        option.textContent = course.course_code + ' · ' + course.course_name + ' · Sem ' + course.semester;
        mobilePicker.appendChild(option);
      });
      mobilePicker.value = selection.course_code;
    }
    setSelectedStudyCourse(selection, { updateHash: true });
  }

  async function loadStudySyllabus() {
    var container = document.getElementById('study-courses');
    if (!container || !window.CampusSyncBridge) return;
    try {
      var catalogResults = await Promise.all([
        window.CampusSyncBridge.request('/study-syllabi/2026-27'),
        window.CampusSyncBridge.request('/materials?section=study').catch(function () { return { items: [] }; }),
        window.CampusSyncBridge.request('/materials?section=program').catch(function () { return { items: [] }; })
      ]);
      studySyllabusCatalog = catalogResults[0];
      studyMaterialResources = catalogResults[1].items || [];
      programReferenceResources = catalogResults[2].items || [];
      rememberMaterialResources(studyMaterialResources);
      rememberMaterialResources(programReferenceResources);
      var referenceHost = document.getElementById('study-program-reference-file');
      if (referenceHost) {
        referenceHost.replaceChildren();
        programReferenceResources.forEach(function (resource) { referenceHost.appendChild(makeMaterialCard(resource)); });
      }
      var meta = document.getElementById('study-material-meta');
      if (meta) meta.textContent = studySyllabusCatalog.course_count + ' courses · ' +
        studySyllabusCatalog.detailed_course_count + ' detailed syllabi · ' +
        studySyllabusCatalog.program_outcomes.length + ' program outcomes · ' + studyMaterialResources.length + ' course files';
      var groupFilter = document.getElementById('study-module-filter');
      if (groupFilter) {
        var groups = Array.from(new Set((studySyllabusCatalog.courses || []).map(function (course) { return course.module; }).filter(Boolean)));
        groups.sort(function (a, b) { return a.localeCompare(b, undefined, { numeric: true }); });
        groups.forEach(function (groupName) {
          var option = document.createElement('option');
          option.value = groupName;
          option.textContent = groupName;
          groupFilter.appendChild(option);
        });
      }
      renderStudySyllabus(studySyllabusCatalog);
      var outcomeDetails = document.getElementById('study-program-outcomes');
      var outcomeList = outcomeDetails?.querySelector('.study-outcome-list');
      if (outcomeDetails && outcomeList && studySyllabusCatalog.program_outcomes?.length) {
        outcomeList.replaceChildren();
        studySyllabusCatalog.program_outcomes.forEach(function (outcome) {
          var item = document.createElement('p');
          var label = document.createElement('strong');
          label.textContent = outcome.code + ': ';
          item.append(label, document.createTextNode(outcome.description));
          outcomeList.appendChild(item);
        });
        outcomeDetails.hidden = false;
      }
    } catch (error) {
      var meta = document.getElementById('study-material-meta');
      if (meta) meta.textContent = 'The course catalog could not be loaded.';
      container.replaceChildren();
      var message = document.createElement('p');
      message.className = 'res empty';
      message.textContent = error.message || 'The course catalog could not be loaded.';
      var retry = document.createElement('button');
      retry.type = 'button';
      retry.className = 'quiet-button';
      retry.id = 'study-material-retry';
      retry.textContent = 'Try again';
      container.append(message, retry);
      var detail = document.getElementById('study-course-detail');
      if (detail) {
        detail.removeAttribute('aria-labelledby');
        detail.replaceChildren();
        var detailMessage = document.createElement('div');
        detailMessage.className = 'study-detail-placeholder';
        detailMessage.textContent = 'Refresh the course catalog to open a course.';
        detail.appendChild(detailMessage);
      }
    }
  }

  function activateStudyMaterialTab(tabId, focusTab) {
    if (!studyMaterialTabs.some(function (tab) { return tab.id === tabId; })) return;
    activeStudyMaterialTab = tabId;
    var course = (studySyllabusCatalog?.courses || []).find(function (item) { return item.course_code === selectedStudyCourseCode; });
    if (!course) return;
    renderStudyCourse(course, activeStudyMaterialTab);
    updateStudyMaterialHash(course.course_code, activeStudyMaterialTab);
    if (focusTab) {
      var tab = document.querySelector('[data-study-tab="' + tabId + '"]');
      if (tab) tab.focus();
    }
  }

  function examPage() {
    return '<div class="page-enter">' + pageTop('EXAM INFORMATION', 'Exams & assessments', 'Keep exam dates, reporting times, rooms and instructions together.') +
      '<div id="amcat-content" class="amcat-content" aria-live="polite"><p class="res empty">Loading AMCAT exam information…</p></div>' +
      '<section class="exam-drive-panel"><div class="panel-heading compact"><div><p class="page-kicker">DRIVE MATERIALS · SEMESTER I 2026–27</p><h2>Mid-semester records</h2></div><span class="source-note">Bibwewadi and Kondhwa</span></div>' +
      '<p class="exam-source-note">These source records are from November 2026 and are shown for reference. No venue was listed in the schedule file.</p>' +
      '<div id="drive-midsem-schedule" class="exam-drive-schedule" aria-live="polite"><p class="res empty">Loading the imported schedule…</p></div>' +
      '<div class="panel-heading compact exam-drive-heading"><div><p class="page-kicker">ORIGINAL DOCUMENTS</p><h3>Past papers and notices</h3></div></div>' +
      '<div id="drive-exam-resources" class="study-resource-list" aria-live="polite"><p class="res empty">Loading exam documents…</p></div>' +
      '<div class="panel-heading compact exam-drive-heading"><div><p class="page-kicker">OFFLINE ESE EXAM GUIDE</p><h3>Before, during and after the exam</h3></div></div>' +
      '<p class="exam-source-note">This checklist is summarized from an offline ESE notice. Confirm that it applies to your exam and follow the latest notice from your institute.</p>' +
      '<div id="drive-exam-checklist" class="exam-checklist" aria-live="polite"><p class="res empty">Loading the student checklist…</p></div>' +
      '</section>' +
      '<section class="exam-schedules"><div class="panel-heading compact"><div><p class="page-kicker">GENERAL SCHEDULE</p><h2>Other exam dates</h2></div></div>' +
      '<section class="exam-toolbar"><p id="exam-scope-note">Showing general exam notices. Choose your timetable cohort to include scoped entries.</p>' +
      '<label class="exam-past-toggle"><input type="checkbox" id="exam-show-past"><span>Show past exams</span></label></section>' +
      '<div id="d-exams" class="exam-list" aria-live="polite"><p class="res empty">Loading official exam information…</p></div>' +
      '</section><section class="exam-tip"><h3>Official information only</h3><p>Entries include their source so dates and venues can be checked. Student-specific seat numbers are kept out of this shared schedule.</p></section></div>';
  }

  function examDateLabel(value) {
    var parsed = new Date(String(value || '') + 'T12:00:00');
    if (isNaN(parsed.getTime())) return { day: '—', month: 'Date not listed', full: String(value || '') };
    return {
      day: new Intl.DateTimeFormat(undefined, { day: '2-digit' }).format(parsed),
      month: new Intl.DateTimeFormat(undefined, { month: 'short' }).format(parsed),
      full: new Intl.DateTimeFormat(undefined, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).format(parsed)
    };
  }

  function renderExamSchedules(entries) {
    var container = document.getElementById('d-exams');
    if (!container) return;
    container.replaceChildren();
    var showPast = !!document.getElementById('exam-show-past')?.checked;
    var today = localDateISO();
    var rows = (entries || []).filter(function (item) {
      return showPast || item.status === 'Cancelled' || String(item.exam_date) >= today;
    });
    if (!rows.length) {
      var empty = document.createElement('p');
      empty.className = 'res empty';
      if (entries && entries.length) {
        empty.textContent = 'No upcoming exams are listed. Turn on “Show past exams” to review earlier entries.';
      } else if (window.CS_EXAM_SCOPE_SELECTED) {
        empty.textContent = 'No official exam entries have been added for this timetable yet. Check back when an official schedule is available.';
      } else {
        empty.appendChild(document.createTextNode('No general exam notices have been added yet. Choose your cohort to include scoped schedules. '));
        var timetableLink = document.createElement('a');
        timetableLink.href = '#app/timetable';
        timetableLink.className = 'text-link';
        timetableLink.textContent = 'Choose timetable cohort →';
        empty.appendChild(timetableLink);
      }
      container.appendChild(empty);
      return;
    }

    rows.forEach(function (item) {
      var card = document.createElement('article');
      card.className = 'exam-entry' + (item.status === 'Cancelled' ? ' is-cancelled' : '');
      var date = examDateLabel(item.exam_date);
      var dateBlock = document.createElement('div');
      dateBlock.className = 'exam-date-block';
      var day = document.createElement('strong');
      day.textContent = date.day;
      var month = document.createElement('span');
      month.textContent = date.month;
      dateBlock.append(day, month);

      var content = document.createElement('div');
      content.className = 'exam-entry-content';
      var heading = document.createElement('div');
      heading.className = 'exam-entry-heading';
      var titleWrap = document.createElement('div');
      var kind = document.createElement('p');
      kind.className = 'page-kicker';
      kind.textContent = item.exam_type || 'Exam';
      var title = document.createElement('h2');
      title.textContent = item.title;
      titleWrap.append(kind, title);
      var status = document.createElement('span');
      status.className = 'exam-status status-' + String(item.status || 'Scheduled').toLowerCase();
      status.textContent = item.status || 'Scheduled';
      heading.append(titleWrap, status);

      var details = document.createElement('div');
      details.className = 'exam-facts';
      var course = [item.course_code, item.course_name].filter(Boolean).join(' · ');
      var time = item.start_time
        ? formatTime(item.start_time) + (item.end_time ? '–' + formatTime(item.end_time) : ' onwards')
        : 'Time not listed';
      [
        { label: 'Date', value: date.full },
        { label: 'Time', value: time },
        { label: 'Course', value: course || 'Course details not listed' },
        { label: 'Venue', value: item.venue || 'Venue not listed' }
      ].forEach(function (fact) {
        var line = document.createElement('p');
        var label = document.createElement('span');
        label.textContent = fact.label;
        var value = document.createElement('strong');
        value.textContent = fact.value;
        line.append(label, value);
        details.appendChild(line);
      });

      content.append(heading, details);
      if (item.instructions) {
        var instructions = document.createElement('p');
        instructions.className = 'exam-instructions';
        instructions.textContent = item.instructions;
        content.appendChild(instructions);
      }
      var sourceText = [item.source_channel, item.source_reference, item.source_published_at ? 'published ' + item.source_published_at : ''].filter(Boolean).join(' · ');
      if (sourceText || item.source_url) {
        var source = document.createElement('div');
        source.className = 'exam-source';
        if (sourceText) {
          var label = document.createElement('span');
          label.textContent = 'Source: ' + sourceText;
          source.appendChild(label);
        }
        if (item.source_url) {
          var link = document.createElement('a');
          link.href = item.source_url;
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
          link.textContent = 'Open official notice';
          source.appendChild(link);
        }
        content.appendChild(source);
      }
      card.append(dateBlock, content);
      container.appendChild(card);
    });
  }

  async function loadExamSchedules() {
    var container = document.getElementById('d-exams');
    if (!container || !window.CampusSyncBridge) return;
    var params = new URLSearchParams();
    var cohort = null;
    try { cohort = JSON.parse(localStorage.getItem('cs_timetable_cohort') || 'null'); } catch (error) {}
    if (cohort) {
      ['campus', 'branch', 'division', 'lab_batch', 'language_group', 'academic_year', 'term'].forEach(function (key) {
        if (cohort[key]) params.set(key, cohort[key]);
      });
    }
    var note = document.getElementById('exam-scope-note');
    window.CS_EXAM_SCOPE_SELECTED = !!(cohort && cohort.branch && cohort.division);
    if (note && cohort && cohort.branch && cohort.division) {
      note.textContent = 'Showing general notices and entries for ' + cohort.branch + ' · Division ' + cohort.division + (cohort.lab_batch ? ' · ' + cohort.lab_batch : '') + '.';
    }
    try {
      var rows = await window.CampusSyncBridge.request('/exams' + (params.size ? '?' + params.toString() : ''));
      window.CS_EXAM_SCHEDULES = rows;
      renderExamSchedules(rows);
    } catch (error) {
      container.replaceChildren();
      var message = document.createElement('p');
      message.className = 'res empty';
      message.textContent = error.message || 'Exam information could not be loaded.';
      container.appendChild(message);
    }
  }

  function renderDriveExamData(guide) {
    var scheduleHost = document.getElementById('drive-midsem-schedule');
    var checklistHost = document.getElementById('drive-exam-checklist');
    if (scheduleHost) {
      scheduleHost.replaceChildren();
      var tableWrap = document.createElement('div');
      tableWrap.className = 'exam-drive-table-wrap';
      var table = document.createElement('table');
      table.className = 'exam-drive-table';
      var caption = document.createElement('caption');
      caption.textContent = 'FY B.Tech Semester I mid-semester schedule, academic year 2026–27';
      table.appendChild(caption);
      var head = document.createElement('thead');
      var headingRow = document.createElement('tr');
      ['Date', 'Course', 'Module', 'Time', 'Record'].forEach(function (label) {
        var th = document.createElement('th');
        th.scope = 'col';
        th.textContent = label;
        headingRow.appendChild(th);
      });
      head.appendChild(headingRow);
      var bodyRows = document.createElement('tbody');
      (guide.schedule || []).forEach(function (item) {
        var row = document.createElement('tr');
        var dateCell = document.createElement('td');
        dateCell.textContent = examDateLabel(item.date).full;
        var courseCell = document.createElement('td');
        var courseName = document.createElement('strong');
        courseName.textContent = item.course_name;
        var code = document.createElement('small');
        code.textContent = item.course_code;
        courseCell.append(courseName, code);
        var moduleCell = document.createElement('td');
        moduleCell.textContent = 'Module ' + item.module;
        var timeCell = document.createElement('td');
        timeCell.textContent = formatTime(item.start_time) + '–' + formatTime(item.end_time);
        var stateCell = document.createElement('td');
        var state = document.createElement('span');
        state.className = 'exam-history-badge';
        state.textContent = item.status || 'Past';
        stateCell.appendChild(state);
        row.append(dateCell, courseCell, moduleCell, timeCell, stateCell);
        bodyRows.appendChild(row);
      });
      table.append(head, bodyRows);
      tableWrap.appendChild(table);
      scheduleHost.appendChild(tableWrap);
      if (guide.schedule_resource_id && materialResourceById[guide.schedule_resource_id]) {
        var source = makeMaterialCard(materialResourceById[guide.schedule_resource_id]);
        source.classList.add('exam-source-file-card');
        scheduleHost.appendChild(source);
      }
    }
    if (checklistHost) {
      checklistHost.replaceChildren();
      (guide.checklist || []).forEach(function (group, index) {
        var details = document.createElement('details');
        details.className = 'exam-checklist-group';
        details.open = index === 0;
        var summary = document.createElement('summary');
        summary.textContent = group.group;
        var list = document.createElement('ul');
        (group.items || []).forEach(function (instruction) {
          var item = document.createElement('li');
          item.textContent = instruction;
          list.appendChild(item);
        });
        details.append(summary, list);
        checklistHost.appendChild(details);
      });
      if (guide.source_note) {
        var note = document.createElement('p');
        note.className = 'fine-print';
        note.textContent = guide.source_note;
        checklistHost.appendChild(note);
      }
      if (guide.instructions_resource_id && materialResourceById[guide.instructions_resource_id]) {
        checklistHost.appendChild(makeMaterialCard(materialResourceById[guide.instructions_resource_id]));
      }
    }
  }

  function renderDriveExamResources(items) {
    var host = document.getElementById('drive-exam-resources');
    if (!host) return;
    host.replaceChildren();
    var documents = (items || []).filter(function (item) { return item.resource_type !== 'exam_schedule_source' && item.resource_type !== 'exam_instructions'; });
    if (!documents.length) {
      var empty = document.createElement('p');
      empty.className = 'res empty';
      empty.textContent = 'No extra past papers or assessment notices are listed.';
      host.appendChild(empty);
      return;
    }
    documents.forEach(function (resource) { host.appendChild(makeMaterialCard(resource)); });
  }

  async function loadDriveExamInformation() {
    var scheduleHost = document.getElementById('drive-midsem-schedule');
    if (!scheduleHost || !window.CampusSyncBridge) return;
    try {
      var results = await Promise.all([
        window.CampusSyncBridge.request('/materials?section=exams'),
        window.CampusSyncBridge.request('/exam-guide')
      ]);
      examDriveResources = results[0].items || [];
      rememberMaterialResources(examDriveResources);
      renderDriveExamResources(examDriveResources);
      renderDriveExamData(results[1]);
    } catch (error) {
      scheduleHost.replaceChildren();
      var message = document.createElement('p');
      message.className = 'res empty';
      message.textContent = error.message || 'The imported exam information could not be loaded.';
      scheduleHost.appendChild(message);
    }
  }

  function amcatDate(value, options) {
    if (!value) return 'To be confirmed';
    var parsed = new Date(String(value) + 'T12:00:00');
    return isNaN(parsed.getTime()) ? String(value) : new Intl.DateTimeFormat(undefined, options || {
      day: 'numeric', month: 'short', year: 'numeric'
    }).format(parsed);
  }

  function amcatList(items, className) {
    var list = document.createElement('ul');
    if (className) list.className = className;
    (items || []).forEach(function (text) {
      var line = document.createElement('li');
      line.textContent = text;
      list.appendChild(line);
    });
    return list;
  }

  function amcatDisclosure(host, title, items) {
    if (!items || !items.length) return;
    var details = document.createElement('details');
    details.className = 'amcat-disclosure';
    var summary = document.createElement('summary');
    summary.textContent = title + ' (' + items.length + ')';
    details.append(summary, amcatList(items));
    host.appendChild(details);
  }

  function renderAmcat(program) {
    var container = document.getElementById('amcat-content');
    if (!container) return;
    container.replaceChildren();
    var section = document.createElement('section');
    section.className = 'amcat-card';
    section.setAttribute('aria-labelledby', 'amcat-title');

    var header = document.createElement('header');
    header.className = 'amcat-header';
    var titleBlock = document.createElement('div');
    var kicker = document.createElement('p');
    kicker.className = 'page-kicker';
    kicker.textContent = 'PLACEMENT ASSESSMENT';
    var title = document.createElement('h2');
    title.id = 'amcat-title';
    title.textContent = program.title;
    titleBlock.append(kicker, title);
    var badge = document.createElement('span');
    badge.className = 'exam-status status-' + String(program.status || 'Scheduled').toLowerCase();
    badge.textContent = program.status || 'Scheduled';
    header.append(titleBlock, badge);

    var dateRange = document.createElement('div');
    dateRange.className = 'amcat-date-range';
    var rangeKicker = document.createElement('span');
    rangeKicker.textContent = 'EXAM WINDOW';
    var rangeValue = document.createElement('strong');
    rangeValue.textContent = amcatDate(program.date_start) + ' – ' + amcatDate(program.date_end);
    dateRange.append(rangeKicker, rangeValue);

    var facts = document.createElement('div');
    facts.className = 'amcat-facts';
    [
      { label: 'Format', value: program.format_label || 'Not specified' },
      { label: 'Duration', value: program.duration_min && program.duration_max ? program.duration_min + '–' + program.duration_max + ' minutes' : 'Not specified' },
      { label: 'Total score', value: program.total_marks ? program.total_marks + ' marks' : 'Not specified' },
      { label: 'Location', value: program.venue_note || 'Confirm with your department' }
    ].forEach(function (fact) {
      var block = document.createElement('div');
      var label = document.createElement('span');
      label.textContent = fact.label;
      var value = document.createElement('p');
      value.textContent = fact.value;
      block.append(label, value);
      facts.appendChild(block);
    });

    var slot = document.createElement('p');
    slot.className = 'amcat-slot-note';
    slot.textContent = program.slot_note || '';
    var eligibility = document.createElement('p');
    eligibility.className = 'amcat-eligibility';
    eligibility.textContent = program.eligibility_note || '';

    var modules = document.createElement('section');
    modules.className = 'amcat-subsection';
    var modulesHeading = document.createElement('h3');
    modulesHeading.textContent = 'Syllabus and module timing';
    var moduleGrid = document.createElement('div');
    moduleGrid.className = 'amcat-module-grid';
    (program.modules || []).forEach(function (module) {
      var card = document.createElement('article');
      card.className = 'amcat-module';
      var moduleHeader = document.createElement('div');
      var moduleName = document.createElement('h4');
      moduleName.textContent = module.name;
      var timing = document.createElement('span');
      timing.textContent = module.duration_min === module.duration_max
        ? (module.duration_min || 0) + ' min'
        : (module.duration_min || 0) + '–' + (module.duration_max || 0) + ' min';
      moduleHeader.append(moduleName, timing);
      card.append(moduleHeader, amcatList(module.topics, 'amcat-topic-list'));
      moduleGrid.appendChild(card);
    });
    modules.append(modulesHeading, moduleGrid);

    var content = document.createElement('section');
    content.className = 'amcat-subsection amcat-guidance';
    var guidanceHeading = document.createElement('h3');
    guidanceHeading.textContent = 'Test day details';
    content.appendChild(guidanceHeading);
    if (program.scoring_note) {
      var scoring = document.createElement('p');
      scoring.className = 'amcat-scoring-note';
      scoring.textContent = program.scoring_note;
      content.appendChild(scoring);
    }
    if (program.proctoring_note) {
      var proctoring = document.createElement('p');
      proctoring.className = 'amcat-proctoring-note';
      proctoring.textContent = program.proctoring_note;
      content.appendChild(proctoring);
    }
    amcatDisclosure(content, 'Technical requirements', program.requirements);
    amcatDisclosure(content, 'Rules during the test', program.test_rules);
    amcatDisclosure(content, 'How to start', program.start_steps);
    amcatDisclosure(content, 'Suggested English references', program.prep_resources);
    amcatDisclosure(content, 'Items to confirm with faculty', program.clarifications);

    section.append(header, dateRange, facts);
    if (slot.textContent) section.appendChild(slot);
    if (eligibility.textContent) section.appendChild(eligibility);
    section.append(modules, content);
    container.appendChild(section);
  }

  async function loadAmcat() {
    var container = document.getElementById('amcat-content');
    if (!container || !window.CampusSyncBridge) return;
    try {
      var program = await window.CampusSyncBridge.request('/exam-programs/amcat');
      renderAmcat(program);
    } catch (error) {
      container.replaceChildren();
      var message = document.createElement('p');
      message.className = 'res empty';
      message.textContent = error.message || 'AMCAT information could not be loaded.';
      container.appendChild(message);
    }
  }

  function morePage() {
    return '<div class="page-enter">' + pageTop('YOUR CAMPUS TOOLBOX', 'More for your week', 'A few useful corners, gathered here so your home stays clear.') +
      '<nav class="more-list" aria-label="More CampusSync pages">' +
      '<a href="#app/spaces"><span class="more-mark">▦</span><span><b>Empty classrooms</b><small>Room finder; waiting for verified room data</small></span><span aria-hidden="true">→</span></a>' +
      '<a href="#app/connect"><span class="more-mark">↔</span><span><b>Bro Connect</b><small>Find a shared free time</small></span><span aria-hidden="true">→</span></a>' +
      '<a href="#app/teachers"><span class="more-mark">⌕</span><span><b>Find a teacher</b><small>Search names in your timetable feed</small></span><span aria-hidden="true">→</span></a>' +
      '<a href="#app/community"><span class="more-mark">✳</span><span><b>Forum</b><small>Campus notices are available; discussions are coming later</small></span><span aria-hidden="true">→</span></a>' +
      '<a href="#app/missing"><span class="more-mark">⌕</span><span><b>Missing Things</b><small>Report and search lost or found belongings</small></span><span aria-hidden="true">→</span></a>' +
      '<a href="#app/events"><span class="more-mark">✳</span><span><b>Campus events</b><small>Meetups and dates on your calendar</small></span><span aria-hidden="true">→</span></a>' +
      '<a href="#app/exams"><span class="more-mark">◷</span><span><b>Exams and assessments</b><small>Schedules, source notices and exam instructions</small></span><span aria-hidden="true">→</span></a>' +
      '<a href="#app/materials"><span class="more-mark">▤</span><span><b>Study materials</b><small>Notes, slides, question banks, assignments, practicals and syllabi</small></span><span aria-hidden="true">→</span></a>' +
      '<a href="#app/opportunities"><span class="more-mark">◇</span><span><b>Scholarships</b><small>Government, private and other opportunities from the supplied guide</small></span><span aria-hidden="true">→</span></a>' +
      '<a href="#app/engagement"><span class="more-mark">◉</span><span><b>Division board &amp; survey</b><small>Share account-unlinked, fixed-choice feedback and see aggregate participation</small></span><span aria-hidden="true">→</span></a>' +
      '<a href="#app/study"><span class="more-mark">✳</span><span><b>Study planner</b><small>Build a steady plan around your classes</small></span><span aria-hidden="true">→</span></a>' +
      '<a href="#app/settings"><span class="more-mark">⚙</span><span><b>Reminder Ranger</b><small>Lecture reminders, theme and account settings</small></span><span aria-hidden="true">→</span></a>' +
      '</nav><p class="fine-print">CampusSync is an unofficial student project. Verify room and exam information with official notices.</p></div>';
  }

  function engagementPage() {
    var cohort = readSavedCohort() || {};
    var cohortLabel = cohort.branch && cohort.division
      ? escapeHtml(String(cohort.branch).toUpperCase() + ' · Division ' + String(cohort.division).toUpperCase())
      : 'Choose a saved timetable cohort first';
    var answers = [
      ['timetable', 'Timetable accuracy'],
      ['announcements', 'Announcements'],
      ['study_materials', 'Study materials'],
      ['exam_info', 'Exam information'],
      ['missing_things', 'Missing Things'],
      ['reminders', 'Class reminders']
    ];
    return '<div class="page-enter">' + pageTop('CAMPUS FEEDBACK', 'Division board &amp; survey', 'A small, optional monthly pulse to help choose what CampusSync improves next.') +
      '<section class="engagement-layout"><section class="engagement-panel pulse-panel"><div class="panel-heading compact"><div><p class="page-kicker">MONTHLY CAMPUS PULSE</p><h2>Help set the next priority.</h2></div></div>' +
      '<p id="pulse-period-label" class="engagement-note">Loading current pulse…</p>' +
      '<p class="engagement-cohort">Your response group: <strong id="pulse-cohort-label">' + cohortLabel + '</strong></p>' +
      '<form id="pulse-survey-form" class="pulse-form" novalidate>' +
      '<fieldset><legend>What should CampusSync improve first?</legend><div class="pulse-answer-grid">' + answers.map(function (answer) {
        return '<label class="pulse-answer"><input type="radio" name="answer" value="' + answer[0] + '" required><span>' + answer[1] + '</span></label>';
      }).join('') + '</div></fieldset>' +
      '<label class="pulse-consent"><input type="checkbox" id="pulse-consent" required><span>I’m choosing to submit this response. It also counts as one browser-profile participation point for my division this month.</span></label>' +
      '<button class="btn primary" id="pulse-submit" type="submit" ' + (cohort.branch && cohort.division ? '' : 'disabled') + '>Submit private response</button>' +
      '</form><div id="pulse-submission-status" class="pulse-status" role="status" aria-live="polite">' +
      (cohort.branch && cohort.division ? 'Participation is optional. You can withdraw this month’s response from this browser.' : 'Open Timetable and save your branch and division before responding.') + '</div>' +
      '<div id="pulse-response-actions" class="pulse-response-actions" hidden><button class="quiet-button" id="pulse-withdraw" type="button">Withdraw this month’s response</button></div>' +
      '<details class="pulse-privacy"><summary>How privacy and the division board work</summary><ul>' +
      '<li>No name, PRN, email, account ID, free-text answer, or exact submission time is stored with a response. Sign-in is used to access the feature, but the response row is not linked to that account.</li>' +
      '<li>A random browser token prevents repeat submissions from the same browser profile during the month. Its stored hash is scoped to that month. Shared browsers share one ballot; clearing browser data can allow another.</li>' +
      '<li>The selected branch and division, fixed-choice answer, month, and submission date are stored. Only divisions with at least 20 responses appear; answer categories under 5 are hidden. Displayed counts are rounded to the nearest 5.</li>' +
      '<li>The board ranks raw voluntary submission counts, not participation rates, grades, or individual activity. Division sizes and student enrollment are not verified, so rankings are approximate and for product feedback only. Responses older than 90 days are removed. You can withdraw your current response using this browser.</li>' +
      '</ul></details></section>' +
      '<section class="engagement-panel"><div class="panel-heading compact"><div><p class="page-kicker">OPT-IN PARTICIPATION</p><h2>Division board</h2></div></div>' +
      '<p id="pulse-board-note" class="engagement-note">Loading this month’s aggregate…</p><ol id="pulse-board" class="pulse-board" aria-live="polite"></ol></section>' +
      '<section class="engagement-panel pulse-results-panel"><div class="panel-heading compact"><div><p class="page-kicker">AGGREGATE FEEDBACK</p><h2>What students chose</h2></div></div>' +
      '<p id="pulse-results-note" class="engagement-note">Results appear after a division reaches the privacy threshold.</p><div id="pulse-results" class="pulse-results" aria-live="polite"></div></section></section></div>';
  }

  function opportunitiesPage() {
    return '<div class="page-enter">' + pageTop('FUNDING AND SUPPORT', 'Scholarships', 'Browse 2026–27 government, private and other scholarship opportunities from the shared directory.') +
      '<section class="opportunity-summary"><div><p class="page-kicker">SCHOLARSHIP DIRECTORY</p><h2>Find support that fits.</h2><p id="opportunity-summary-text">Loading scholarship opportunities…</p></div>' +
      '<a class="text-link" href="#app/materials">Browse study materials →</a></section>' +
      '<section class="opportunity-library"><div class="opportunity-controls"><label>Search opportunities<input type="search" id="opportunity-query" placeholder="Scheme, provider or eligibility" autocomplete="off"></label>' +
      '<label>Provider<select id="opportunity-provider"><option value="all">All providers</option><option value="Government">Government</option><option value="Private / other">Private and other</option></select></label></div>' +
      '<p class="opportunity-source-note" id="opportunity-source-note" role="note"></p><div id="opportunity-source-file"></div>' +
      '<div id="opportunity-list" class="opportunity-list" aria-live="polite"><p class="res empty">Loading scholarship opportunities…</p></div></section></div>';
  }

  function renderScholarships() {
    var host = document.getElementById('opportunity-list');
    if (!host || !scholarshipCatalog) return;
    var query = (document.getElementById('opportunity-query')?.value || '').trim().toLowerCase();
    var provider = document.getElementById('opportunity-provider')?.value || 'all';
    var items = (scholarshipCatalog.items || []).filter(function (item) {
      var searchable = [item.title, item.provider_type, item.eligibility, item.award, item.portal_label].filter(Boolean).join(' ').toLowerCase();
      return (provider === 'all' || item.provider_type === provider) && (!query || searchable.includes(query));
    });
    host.replaceChildren();
    if (!items.length) {
      var empty = document.createElement('p');
      empty.className = 'res empty';
      empty.textContent = query ? 'No schemes match those words. Try fewer keywords or choose another provider.' : 'No opportunities are listed for this provider.';
      host.appendChild(empty);
      return;
    }
    var today = localDateISO();
    items.forEach(function (item) {
      var card = document.createElement('article');
      card.className = 'opportunity-card';
      var top = document.createElement('div');
      top.className = 'opportunity-card-top';
      var title = document.createElement('h3');
      title.textContent = item.title;
      var providerTag = document.createElement('span');
      providerTag.className = 'opportunity-provider';
      providerTag.textContent = item.provider_type;
      top.append(title, providerTag);
      card.appendChild(top);
      var eligibility = document.createElement('p');
      eligibility.className = 'opportunity-eligibility';
      eligibility.textContent = item.eligibility;
      card.appendChild(eligibility);
      var facts = document.createElement('div');
      facts.className = 'opportunity-facts';
      var deadline = document.createElement('span');
      deadline.className = 'opportunity-deadline';
      if (!item.deadline) {
        deadline.textContent = 'Deadline not listed in source';
      } else {
        var deadlineDate = new Date(String(item.deadline) + 'T12:00:00');
        var todayDate = new Date(today + 'T12:00:00');
        var days = Math.round((deadlineDate.getTime() - todayDate.getTime()) / 86400000);
        var formatted = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', year: 'numeric' }).format(deadlineDate);
        deadline.textContent = days < 0 ? 'Source deadline passed · ' + formatted : days === 0 ? 'Deadline today · ' + formatted : days <= 7 ? 'Closes in ' + days + (days === 1 ? ' day' : ' days') + ' · ' + formatted : 'Deadline · ' + formatted;
        if (days >= 0 && days <= 7) deadline.classList.add('is-soon');
        if (days < 0) deadline.classList.add('is-past');
      }
      facts.appendChild(deadline);
      if (item.award) {
        var award = document.createElement('span');
        award.textContent = 'Award · ' + item.award;
        facts.appendChild(award);
      }
      card.appendChild(facts);
      if (item.portal_url) {
        var link = document.createElement('a');
        link.className = 'text-link opportunity-link';
        link.href = item.portal_url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.textContent = (item.portal_label || 'Open portal') + ' ↗';
        card.appendChild(link);
      }
      host.appendChild(card);
    });
  }

  async function loadScholarships() {
    var host = document.getElementById('opportunity-list');
    if (!host || !window.CampusSyncBridge) return;
    try {
      var results = await Promise.all([
        window.CampusSyncBridge.request('/opportunities/scholarships'),
        window.CampusSyncBridge.request('/materials?section=opportunities')
      ]);
      scholarshipCatalog = results[0];
      opportunityResources = results[1].items || [];
      rememberMaterialResources(opportunityResources);
      var summary = document.getElementById('opportunity-summary-text');
      if (summary) summary.textContent = scholarshipCatalog.items.length + ' schemes · ' + scholarshipCatalog.items.filter(function (item) { return item.provider_type === 'Government'; }).length + ' government · ' + scholarshipCatalog.items.filter(function (item) { return item.provider_type !== 'Government'; }).length + ' non-government';
      var note = document.getElementById('opportunity-source-note');
      if (note) note.textContent = scholarshipCatalog.source_note || '';
      var sourceHost = document.getElementById('opportunity-source-file');
      if (sourceHost) {
        sourceHost.replaceChildren();
        var sourceResource = opportunityResources.find(function (item) { return item.id === scholarshipCatalog.source_resource_id; });
        if (sourceResource) sourceHost.appendChild(makeMaterialCard(sourceResource));
      }
      renderScholarships();
    } catch (error) {
      host.replaceChildren();
      var message = document.createElement('p');
      message.className = 'res empty';
      message.textContent = error.message || 'Scholarship information could not be loaded.';
      host.appendChild(message);
    }
  }

  function pulseBrowserToken() {
    try {
      var existing = localStorage.getItem('cs_pulse_browser_token');
      if (existing && /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(existing)) return existing;
      if (existing) localStorage.removeItem('cs_pulse_browser_token');
      if (!window.crypto || typeof window.crypto.getRandomValues !== 'function') return '';
      var bytes = new Uint8Array(16);
      window.crypto.getRandomValues(bytes);
      bytes[6] = (bytes[6] & 0x0f) | 0x40;
      bytes[8] = (bytes[8] & 0x3f) | 0x80;
      var hex = Array.from(bytes).map(function (byte) { return byte.toString(16).padStart(2, '0'); }).join('');
      var token = [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-');
      localStorage.setItem('cs_pulse_browser_token', token);
      return token;
    } catch (error) { return ''; }
  }

  function renderPulseDashboard(data) {
    var board = document.getElementById('pulse-board');
    var boardNote = document.getElementById('pulse-board-note');
    var results = document.getElementById('pulse-results');
    var resultsNote = document.getElementById('pulse-results-note');
    var form = document.getElementById('pulse-survey-form');
    var actions = document.getElementById('pulse-response-actions');
    var status = document.getElementById('pulse-submission-status');
    var period = document.getElementById('pulse-period-label');
    if (!board || !boardNote || !results || !form || !actions || !status) return;
    if (period) period.textContent = 'Pulse period: ' + data.period;
    board.replaceChildren();
    results.replaceChildren();
    boardNote.textContent = data.leaderboard_note;
    if (data.leaderboard_ready && data.leaderboard.length) {
      data.leaderboard.forEach(function (entry) {
        var item = document.createElement('li');
        var heading = document.createElement('strong');
        heading.textContent = entry.rank + '. ' + entry.branch + ' · Division ' + entry.division;
        var count = document.createElement('span');
        count.textContent = 'About ' + entry.approximate_responses + ' browser submissions';
        item.append(heading, count);
        board.appendChild(item);
      });
    }

    var divisions = Array.isArray(data.divisions) ? data.divisions : [];
    if (!divisions.length) {
      resultsNote.textContent = 'No division has reached the minimum response count this month. Individual or small-group results are not shown.';
    } else {
      resultsNote.textContent = 'Only divisions with at least ' + data.minimum_division_responses + ' responses are shown. Displayed counts are approximate.';
      divisions.forEach(function (division) {
        var section = document.createElement('section');
        section.className = 'pulse-division-result';
        var title = document.createElement('h3');
        title.textContent = division.branch + ' · Division ' + division.division;
        var total = document.createElement('p');
        total.className = 'pulse-result-total';
        total.textContent = 'About ' + division.approximate_responses + ' browser submissions';
        section.append(title, total);
        var list = document.createElement('ul');
        list.className = 'pulse-choice-results';
        division.answers.forEach(function (answer) {
          var item = document.createElement('li');
          var label = document.createElement('span');
          label.textContent = answer.label;
          var count = document.createElement('strong');
          count.textContent = '≈ ' + answer.approximate_responses;
          item.append(label, count);
          list.appendChild(item);
        });
        section.appendChild(list);
        if (division.has_suppressed_answers) {
          var hidden = document.createElement('p');
          hidden.className = 'pulse-suppressed-note';
          hidden.textContent = 'Some answer categories are hidden because fewer than ' + data.minimum_answer_responses + ' responses selected them.';
          section.appendChild(hidden);
        }
        results.appendChild(section);
      });
    }

    var submitted = false;
    try { submitted = localStorage.getItem('cs_pulse_submitted_' + data.period) === 'true'; } catch (error) {}
    form.hidden = submitted;
    actions.hidden = !submitted;
    if (submitted) status.textContent = 'This browser profile has already submitted this month. You can withdraw it below.';
    var token = pulseBrowserToken();
    var submit = document.getElementById('pulse-submit');
    if (submit && !token) {
      submit.disabled = true;
      status.textContent = 'This browser cannot create a private response token. Enable secure browser storage and reload to continue.';
    }
  }

  async function loadEngagement() {
    var host = document.getElementById('pulse-results');
    if (!host || !window.CampusSyncBridge) return;
    var requestId = ++pulseLoadSequence;
    try {
      var data = await window.CampusSyncBridge.request('/community/pulse');
      if (requestId !== pulseLoadSequence || document.getElementById('pulse-results') !== host) return;
      renderPulseDashboard(data);
    } catch (error) {
      if (requestId !== pulseLoadSequence || document.getElementById('pulse-results') !== host) return;
      host.replaceChildren();
      var message = document.createElement('p');
      message.className = 'res empty';
      message.textContent = error.message || 'The community pulse could not be loaded.';
      host.appendChild(message);
      var note = document.getElementById('pulse-board-note');
      if (note) note.textContent = 'Connect to CampusSync and reload to see aggregate results.';
    }
  }

  async function submitPulse(form) {
    var status = document.getElementById('pulse-submission-status');
    var button = document.getElementById('pulse-submit');
    var cohort = readSavedCohort() || {};
    var answer = form.querySelector('input[name="answer"]:checked');
    var consent = document.getElementById('pulse-consent');
    if (!answer || !consent || !consent.checked) {
      if (status) status.textContent = 'Choose one improvement area and confirm the optional participation notice.';
      return;
    }
    if (!cohort.branch || !cohort.division) {
      if (status) status.textContent = 'Save your branch and division in Timetable before submitting.';
      return;
    }
    var cohortLabel = document.getElementById('pulse-cohort-label');
    if (cohortLabel) cohortLabel.textContent = String(cohort.branch).toUpperCase() + ' · Division ' + String(cohort.division).toUpperCase();
    var token = pulseBrowserToken();
    if (!token) {
      if (status) status.textContent = 'Secure browser storage is unavailable, so this response was not sent.';
      return;
    }
    if (button) button.disabled = true;
    if (status) status.textContent = 'Submitting your account-unlinked response…';
    try {
      var result = await window.CampusSyncBridge.request('/community/pulse/responses', {
        method: 'POST',
        body: {
          answer: answer.value,
          branch: cohort.branch,
          division: cohort.division,
          browser_token: token,
          consent: true
        }
      });
      try { localStorage.setItem('cs_pulse_submitted_' + result.period, 'true'); } catch (error) {}
      if (status) status.textContent = result.message;
      await loadEngagement();
    } catch (error) {
      if (status) status.textContent = error.message || 'Your response could not be submitted.';
      if (button) button.disabled = false;
    }
  }

  async function withdrawPulse() {
    var status = document.getElementById('pulse-submission-status');
    var token = pulseBrowserToken();
    if (!token) {
      if (status) status.textContent = 'This browser no longer has the token needed to withdraw the response.';
      return;
    }
    try {
      var result = await window.CampusSyncBridge.request('/community/pulse/withdraw', {
        method: 'POST', body: { browser_token: token }
      });
      try { localStorage.removeItem('cs_pulse_submitted_' + result.period); } catch (error) {}
      if (status) status.textContent = result.message;
      await loadEngagement();
    } catch (error) {
      if (status) status.textContent = error.message || 'Your response could not be withdrawn.';
    }
  }

  function readReminderTypePreferences() {
    var saved = {};
    try { saved = JSON.parse(localStorage.getItem('cs_reminder_types') || '{}') || {}; } catch (error) {}
    var result = {};
    reminderTypes.forEach(function (type) {
      result[type] = reminderTypeLeads.indexOf(String(saved[type] || 'default')) !== -1
        ? String(saved[type] || 'default')
        : 'default';
    });
    return result;
  }

  function reminderTypeSettingsMarkup(preferences, defaultLead) {
    var options = [
      { value: 'default', label: 'Use overall default (' + defaultLead + ' min)' },
      { value: 'off', label: 'Off' },
      { value: '5', label: '5 minutes' },
      { value: '10', label: '10 minutes' },
      { value: '15', label: '15 minutes' },
      { value: '30', label: '30 minutes' }
    ];
    return reminderTypes.map(function (type) {
      return '<label>' + type + '<select data-reminder-type="' + type + '" aria-label="Reminder timing for ' + type.toLowerCase() + '">' +
        options.map(function (option) {
          return '<option value="' + option.value + '" ' + (preferences[type] === option.value ? 'selected' : '') + '>' + option.label + '</option>';
        }).join('') + '</select></label>';
    }).join('');
  }

  function settingsPage() {
    var enabled = false;
    var soundEnabled = true;
    var lead = '5';
    var ringtone = 'chime';
    var typePreferences = readReminderTypePreferences();
    try {
      enabled = localStorage.getItem('cs_reminder_enabled') === 'true';
      soundEnabled = localStorage.getItem('cs_reminder_sound') !== 'false';
      lead = localStorage.getItem('cs_reminder_lead') || '5';
      ringtone = localStorage.getItem('cs_reminder_ringtone') || 'chime';
    } catch (error) {}
    if (['5', '10', '15', '30'].indexOf(lead) === -1) lead = '5';
    if (['chime', 'bell', 'soft-pulse'].indexOf(ringtone) === -1) ringtone = 'chime';
    return '<div class="page-enter">' + pageTop('LECTURE REMINDERS', 'Reminder Ranger', 'Get a clear heads-up before class, with a sound alarm when CampusSync is in the foreground.') +
      '<section class="settings-sheet"><div class="setting-row"><div><p class="page-kicker">APPEARANCE</p><h2>Choose your theme</h2><p>Keep the page easy on your eyes, day or night.</p></div>' +
      '<button class="quiet-button" type="button" id="theme-settings">Switch color theme</button></div>' +
      '<div class="setting-row"><div><p class="page-kicker">LECTURE REMINDERS</p><h2>Before class</h2><p>Choose an overall lead time, then adjust it for lectures, labs and tutorials. Settings stay on this device.</p></div>' +
      '<div class="reminder-controls"><label class="switch-label"><input type="checkbox" id="reminder-enabled" ' + (enabled ? 'checked' : '') + '><span>Enable reminders</span></label>' +
      '<label class="switch-label"><input type="checkbox" id="reminder-sound" ' + (soundEnabled ? 'checked' : '') + '><span>Sound alarm</span></label>' +
      '<label>Overall default<select id="reminder-lead"><option value="5" ' + (lead === '5' ? 'selected' : '') + '>5 minutes before</option><option value="10" ' + (lead === '10' ? 'selected' : '') + '>10 minutes before</option><option value="15" ' + (lead === '15' ? 'selected' : '') + '>15 minutes before</option><option value="30" ' + (lead === '30' ? 'selected' : '') + '>30 minutes before</option></select></label>' +
      '<fieldset class="reminder-type-priorities"><legend>Timing by class type</legend><p>Choose Off or a lead time for each type. “Use overall default” follows the setting above.</p>' +
      '<div class="reminder-type-grid">' + reminderTypeSettingsMarkup(typePreferences, lead) + '</div></fieldset>' +
      '<label>Ringtone<select id="reminder-ringtone"><option value="chime" ' + (ringtone === 'chime' ? 'selected' : '') + '>Chime</option><option value="bell" ' + (ringtone === 'bell' ? 'selected' : '') + '>Bell</option><option value="soft-pulse" ' + (ringtone === 'soft-pulse' ? 'selected' : '') + '>Soft pulse</option></select></label>' +
      '<button class="quiet-button" type="button" id="reminder-test-sound">Preview sound</button>' +
      '<p class="fine-print" id="reminder-status" role="status" aria-live="polite">In-app alerts work while CampusSync is open. Optional system notifications require your permission and may not run after the browser closes.</p></div></div>' +
      '<div class="setting-row account-row"><div><p class="page-kicker">YOUR ACCOUNT</p><h2 id="settings-name">CampusSync account</h2><p id="settings-role"></p></div><button class="quiet-button" type="button" id="settings-logout">Log out</button></div></section></div>';
  }

  function pageFor(route, user) {
    switch (route) {
      case 'timetable': return timetablePage();
      case 'tasks': return tasksPage();
      case 'events': return eventsPage(user);
      case 'missing': return missingThingsPage();
      case 'spaces': return spacesPage();
      case 'connect': return connectPage();
      case 'teachers': return teachersPage();
      case 'community': return communityPage(user);
      case 'engagement': return engagementPage();
      case 'study': return studyPage();
      case 'materials': return studyMaterialsPage();
      case 'exams': return examPage();
      case 'opportunities': return opportunitiesPage();
      case 'more': return morePage();
      case 'settings': return settingsPage();
      default: return todayPage(user);
    }
  }

  function setNav(route) {
    document.querySelectorAll('[data-app-route]').forEach(function (item) {
      var navRoute = ['today', 'timetable', 'tasks', 'events', 'materials'].indexOf(route) !== -1 ? route : 'more';
      var mobileMoreForEvents = item.closest('.mobile-primary-nav') && route === 'events' && item.getAttribute('data-app-route') === 'more';
      var active = item.getAttribute('data-app-route') === navRoute || Boolean(mobileMoreForEvents);
      if (active) item.setAttribute('aria-current', 'page');
      else item.removeAttribute('aria-current');
    });
  }

  function render(user) {
    if (!body) return;
    var route = currentRoute();
    if (navNames.indexOf(route) === -1 && route !== 'connect' && route !== 'teachers' && route !== 'exams' && route !== 'opportunities' && route !== 'engagement' && route !== 'more') route = 'today';
    if (route !== lastRenderedRoute) {
      var appViewport = document.getElementById('app');
      if (appViewport) appViewport.scrollTop = 0;
      lastRenderedRoute = route;
    }
    setNav(route);
    body.innerHTML = pageFor(route, user);
    if (route === 'exams') {
      loadExamSchedules();
      loadAmcat();
      loadDriveExamInformation();
    }
    if (route === 'materials') loadStudySyllabus();
    if (route === 'opportunities') loadScholarships();
    if (route === 'engagement') loadEngagement();
    var title = body.querySelector('h1');
    if (title) {
      title.setAttribute('tabindex', '-1');
      title.focus({ preventScroll: true });
    }
    if (route === 'study') {
      renderStudyPlan();
      var studyDate = document.getElementById('study-date');
      if (studyDate && !studyDate.value) studyDate.value = localDateISO();
    }
    if (route === 'teachers') loadTeachers();
    if (route === 'connect') loadConnectGroups();
    if (route === 'settings') {
      var name = document.getElementById('settings-name');
      var role = document.getElementById('settings-role');
      if (name) name.textContent = user.name || 'CampusSync account';
      if (role) role.textContent = user.role + (user.prn ? ' · PRN ' + user.prn : '');
      checkLectureReminder();
    }
  }

  function minutes(value) {
    var parts = String(value || '').split(':');
    return Number(parts[0]) * 60 + Number(parts[1] || 0);
  }

  function formatTime(value) {
    var parts = String(value || '').split(':');
    if (parts.length < 2) return value || 'Time not listed';
    var date = new Date();
    date.setHours(Number(parts[0]), Number(parts[1]), 0, 0);
    return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(date);
  }

  function updateToday(entries) {
    var target = document.getElementById('today-next');
    if (!target) return;
    var now = new Date();
    var nowMinutes = now.getHours() * 60 + now.getMinutes();
    var today = new Intl.DateTimeFormat(undefined, { weekday: 'long' }).format(now).toLowerCase();
    var sorted = entries.filter(function (item) {
      return String(item.day_of_week || '').toLowerCase().slice(0, 3) === today.slice(0, 3);
    }).sort(function (a, b) { return minutes(a.start_time) - minutes(b.start_time); });
    var current = sorted.find(function (item) {
      var start = minutes(item.start_time);
      var end = item.end_time ? minutes(item.end_time) : start + 60;
      return start <= nowMinutes && nowMinutes < end;
    });
    var next = current || sorted.find(function (item) { return minutes(item.start_time) >= nowMinutes; });
    if (!next) {
      target.innerHTML = '<p class="page-kicker">A LITTLE SPACE IN YOUR DAY</p><h3>No more classes today.</h3><p>Enjoy the breathing room, or use it for one small task.</p>';
      return;
    }
    var status = current ? 'HAPPENING NOW' : 'COMING UP';
    var endText = next.end_time ? ' to ' + formatTime(next.end_time) : '';
    var detail = [next.room && next.room !== 'TBA' ? next.room : '', next.faculty && next.faculty !== 'TBA' ? next.faculty : ''].filter(Boolean).join(' · ');
    target.innerHTML = '<p class="page-kicker">' + status + '</p><h3>' + escapeHtml(next.subject || 'Class') + '</h3><p class="next-time">' +
      formatTime(next.start_time) + endText + '</p>' + (detail ? '<p class="next-detail">' + escapeHtml(detail) + '</p>' : '') +
      '<p class="next-hint">' + (current ? 'You are right on time.' : 'A little heads-up, then off you go.') + '</p>';
  }

  function renderWeek(entries) {
    var container = document.getElementById('d-timetable');
    if (!container) return;
    container.innerHTML = '';
    var grid = document.createElement('div');
    grid.className = 'week-grid';
    grid.setAttribute('role', 'list');
    grid.setAttribute('aria-label', 'Weekly class schedule');
    timetableDays.forEach(function (day) {
      var column = document.createElement('section');
      column.className = 'week-day';
      column.setAttribute('role', 'listitem');
      var heading = document.createElement('h3');
      heading.textContent = day;
      column.appendChild(heading);
      var items = entries.filter(function (entry) { return String(entry.day_of_week || '').toLowerCase().slice(0, 3) === day.toLowerCase().slice(0, 3); })
        .sort(function (a, b) { return minutes(a.start_time) - minutes(b.start_time); });
      if (!items.length) {
        var free = document.createElement('p');
        free.className = 'week-free';
        free.textContent = 'No classes listed';
        column.appendChild(free);
      }
      items.forEach(function (entry) {
        var slot = document.createElement('article');
        slot.className = 'week-slot';
        var time = document.createElement('time');
        time.textContent = formatTime(entry.start_time);
        slot.appendChild(time);
        var name = document.createElement('b');
        name.textContent = entry.subject || 'Class';
        slot.appendChild(name);
        var details = [entry.slot_type, entry.room && entry.room !== 'TBA' ? entry.room : null]
          .filter(Boolean).join(' · ');
        if (details) {
          var small = document.createElement('small');
          small.textContent = details;
          slot.appendChild(small);
        }
        column.appendChild(slot);
      });
      grid.appendChild(column);
    });
    container.appendChild(grid);
    if (!entries.length) {
      var empty = document.createElement('p');
      empty.className = 'res empty';
      empty.textContent = 'No classes are listed for this cohort yet.';
      container.appendChild(empty);
    }
  }

  function timetableQuery(group) {
    var params = new URLSearchParams();
    ['branch', 'division', 'academic_year', 'term', 'campus', 'lab_batch', 'language_group'].forEach(function (key) {
      if (group[key]) params.set(key, group[key]);
    });
    return '/timetable?' + params.toString();
  }

  async function getTimetableGroups() {
    if (Array.isArray(window.CS_TIMETABLE_GROUPS)) return window.CS_TIMETABLE_GROUPS;
    var groups = await window.CampusSyncBridge.request('/timetable/groups');
    window.CS_TIMETABLE_GROUPS = groups;
    return groups;
  }

  function groupLabel(group) {
    return [group.branch, 'Div ' + group.division, group.lab_batch ? 'Batch ' + group.lab_batch : '', group.campus || '']
      .filter(Boolean).join(' · ');
  }

  function loadTeachers() {
    var cohort = readSavedCohort();
    var summary = document.getElementById('teacher-cohort');
    var query = document.getElementById('teacher-query');
    if (summary) {
      summary.textContent = cohort && cohort.branch && cohort.division
        ? 'Showing schedule for ' + groupLabel(cohort)
        : 'Choose a cohort on the Timetable page to search its teacher schedule.';
    }
    if (query) query.disabled = !(cohort && cohort.branch && cohort.division);
    renderTeacherResults();
  }

  function renderTeacherResults() {
    var target = document.getElementById('teacher-results');
    var query = document.getElementById('teacher-query');
    if (!target || !query) return;
    var cohort = readSavedCohort();
    if (!cohort || !cohort.branch || !cohort.division) {
      target.innerHTML = '';
      var choose = document.createElement('p');
      choose.className = 'res empty';
      choose.textContent = 'Select your timetable cohort first, then come back to find teachers.';
      target.appendChild(choose);
      return;
    }
    var term = query.value.trim();
    var sequence = ++teacherSearchSequence;
    if (teacherSearchTimer) window.clearTimeout(teacherSearchTimer);
    target.innerHTML = '';
    if (term.length < 2) {
      var prompt = document.createElement('p');
      prompt.className = 'res empty';
      prompt.textContent = 'Type at least two letters to search imported timetable data.';
      target.appendChild(prompt);
      return;
    }
    var loading = document.createElement('p');
    loading.className = 'res empty';
    loading.textContent = 'Searching imported timetables…';
    target.appendChild(loading);
    teacherSearchTimer = window.setTimeout(function () {
      var now = new Date();
      var params = new URLSearchParams({
        q: term,
        branch: cohort.branch,
        division: cohort.division,
        day_of_week: new Intl.DateTimeFormat('en-US', { weekday: 'long' }).format(now),
        current_time: String(now.getHours()).padStart(2, '0') + ':' + String(now.getMinutes()).padStart(2, '0')
      });
      ['academic_year', 'term', 'campus', 'lab_batch', 'language_group'].forEach(function (key) {
        if (cohort[key]) params.set(key, cohort[key]);
      });
      window.CampusSyncBridge.request('/timetable/teachers/lookup?' + params.toString())
        .then(function (matches) {
          if (sequence !== teacherSearchSequence || !document.getElementById('teacher-results')) return;
          target.innerHTML = '';
          if (!matches.length) {
            var empty = document.createElement('p');
            empty.className = 'res empty';
            empty.textContent = 'No teacher or subject matched that search in ' + groupLabel(cohort) + '.';
            target.appendChild(empty);
            return;
          }
          matches.forEach(function (item) { target.appendChild(renderTeacherProfile(item)); });
        })
        .catch(function (error) {
          if (sequence !== teacherSearchSequence) return;
          target.textContent = error.message || 'Could not search timetable data.';
        });
    }, 220);
  }

  function renderTeacherProfile(item) {
    var card = document.createElement('article');
    card.className = 'teacher-result';
    var heading = document.createElement('h3');
    heading.textContent = item.faculty || 'Faculty name not listed';
    card.appendChild(heading);

    if (item.matched_subjects && item.matched_subjects.length) {
      var subjects = document.createElement('div');
      subjects.className = 'teacher-subjects';
      item.matched_subjects.forEach(function (subject) {
        var chip = document.createElement('span');
        chip.className = 'teacher-subject';
        chip.textContent = subject;
        subjects.appendChild(chip);
      });
      card.appendChild(subjects);
    }

    if (item.is_stale) {
      var stale = document.createElement('p');
      stale.className = 'teacher-data-alert';
      stale.textContent = 'This timetable was imported more than 60 days ago. Confirm the current room with an official notice.';
      card.appendChild(stale);
    }
    if (item.latest_imported_at) {
      var freshness = document.createElement('p');
      freshness.className = 'teacher-freshness';
      freshness.textContent = 'Schedule imported ' + new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(item.latest_imported_at));
      card.appendChild(freshness);
    } else {
      var noFreshness = document.createElement('p');
      noFreshness.className = 'teacher-data-alert';
      noFreshness.textContent = 'Import date is unavailable. Confirm this schedule against an official source.';
      card.appendChild(noFreshness);
    }

    var current = document.createElement('section');
    current.className = 'teacher-period teacher-period-current';
    var currentTitle = document.createElement('h4');
    currentTitle.textContent = 'In progress';
    current.appendChild(currentTitle);
    var currentPeriods = item.current_periods || [];
    if (currentPeriods.length) {
      currentPeriods.forEach(function (period) { current.appendChild(renderTeacherPeriod(period)); });
    } else {
      var noCurrent = document.createElement('p');
      noCurrent.textContent = item.current_status_unknown
        ? 'Current class cannot be confirmed because an earlier period has no end time in this timetable.'
        : 'No class is in progress in this cohort timetable right now.';
      current.appendChild(noCurrent);
    }
    card.appendChild(current);

    var upcoming = document.createElement('section');
    upcoming.className = 'teacher-period teacher-period-upcoming';
    var upcomingTitle = document.createElement('h4');
    upcomingTitle.textContent = 'Next periods';
    upcoming.appendChild(upcomingTitle);
    var list = document.createElement('ol');
    list.className = 'teacher-upcoming-list';
    (item.upcoming_periods || []).forEach(function (period) {
      var entry = document.createElement('li');
      entry.appendChild(renderTeacherPeriod(period));
      list.appendChild(entry);
    });
    if (!list.children.length) {
      var noUpcoming = document.createElement('p');
      noUpcoming.textContent = 'No upcoming periods found in the imported weekly schedule.';
      upcoming.appendChild(noUpcoming);
    } else {
      upcoming.appendChild(list);
    }
    card.appendChild(upcoming);
    return card;
  }

  function renderTeacherPeriod(period) {
    var details = document.createElement('div');
    details.className = 'teacher-period-detail';
    var title = document.createElement('b');
    title.textContent = [period.subject, period.subject_code ? '(' + period.subject_code + ')' : '']
      .filter(Boolean).join(' ');
    var meta = document.createElement('p');
    var time = formatTime(period.start_time) + (period.end_time ? '–' + formatTime(period.end_time) : '');
    var room = period.room && period.room.toLowerCase() !== 'tba' ? period.room : 'Room not listed';
    var campus = period.campus || 'Campus not listed';
    meta.textContent = [period.day_of_week, time, period.slot_type, room, campus].filter(Boolean).join(' · ');
    details.append(title, meta);
    return details;
  }

  function readSavedCohort() {
    try { return JSON.parse(localStorage.getItem('cs_timetable_cohort') || 'null'); } catch (error) { return null; }
  }

  function setCohortOptions(select) {
    if (!select) return;
    select.innerHTML = '<option value="">Choose a cohort</option>';
    connectGroups.forEach(function (group, index) {
      var option = document.createElement('option');
      option.value = String(index);
      option.textContent = groupLabel(group) + ' · ' + group.classes + ' classes';
      select.appendChild(option);
    });
  }

  function loadConnectGroups() {
    var target = document.getElementById('connect-results');
    if (!target) return;
    target.innerHTML = '<p class="res empty">Loading timetable groups…</p>';
    getTimetableGroups().then(function (groups) {
      connectGroups = groups;
      document.querySelectorAll('[data-connect-group]').forEach(setCohortOptions);
      var current = readSavedCohort();
      var label = document.getElementById('connect-self-label');
      if (label) label.textContent = current ? groupLabel(current) : 'Choose your cohort on the timetable page first.';
      updateConnectRoster();
      target.innerHTML = groups.length
        ? '<p class="res empty">Choose one or more imported cohort schedules, then compare.</p>'
        : '<p class="res empty">No timetable groups have been imported yet.</p>';
    }).catch(function (error) {
      target.textContent = error.message || 'Could not load timetable groups.';
    });
  }

  function selectedGroup(select) {
    var index = Number(select.value);
    return select.value !== '' && connectGroups[index] ? connectGroups[index] : null;
  }

  function updateConnectRoster() {
    var status = document.getElementById('connect-count');
    var includeSelf = document.getElementById('connect-include-self');
    var peers = Array.from(document.querySelectorAll('.connect-person'));
    var self = readSavedCohort();
    var count = includeSelf && includeSelf.checked && self && self.branch && self.division ? 1 : 0;
    count += peers.filter(function (person) {
      var select = person.querySelector('[data-connect-group]');
      return Boolean(select && selectedGroup(select));
    }).length;
    if (status) {
      status.textContent = count + ' of 30 participants selected' + (count > 30 ? ' · remove ' + (count - 30) + ' to compare' : '');
    }
    var add = document.getElementById('connect-add-person');
    var maxPeerRows = includeSelf && includeSelf.checked ? 29 : 30;
    if (add) add.hidden = peers.length >= maxPeerRows || count >= 30;
  }

  function invalidateConnectComparison() {
    connectCompareSequence += 1;
    var printButton = document.getElementById('connect-print');
    if (printButton) printButton.hidden = true;
    var compareButton = document.getElementById('connect-compare');
    if (compareButton) compareButton.disabled = false;
    var target = document.getElementById('connect-results');
    if (target) {
      target.replaceChildren();
      var note = document.createElement('p');
      note.className = 'res empty';
      note.textContent = 'Group updated. Compare again to refresh the suggested times.';
      target.appendChild(note);
    }
  }

  function formatSlotTime(value) {
    var time = new Date();
    time.setHours(Math.floor(value / 60), value % 60, 0, 0);
    return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(time);
  }

  function mergeAvailableSlots(slots) {
    var merged = [];
    slots.forEach(function (slot) {
      var previous = merged[merged.length - 1];
      if (previous && previous.day === slot.day && previous.end === slot.start && previous.count === slot.count) {
        previous.end = slot.end;
      } else {
        merged.push({ day: slot.day, start: slot.start, end: slot.end, count: slot.count });
      }
    });
    return merged;
  }

  function appendAvailabilitySection(target, titleText, slots, participants, showCount) {
    var section = document.createElement('section');
    section.className = 'connect-availability-section';
    var heading = document.createElement('h4');
    heading.textContent = titleText;
    section.appendChild(heading);
    if (!slots.length) {
      var empty = document.createElement('p');
      empty.className = 'connect-availability-empty';
      empty.textContent = 'No one-hour window found in this category.';
      section.appendChild(empty);
    } else {
      mergeAvailableSlots(slots).forEach(function (slot) {
        var row = document.createElement('div');
        row.className = 'shared-slot';
        row.textContent = slot.day + ' · ' + formatSlotTime(slot.start) + '–' + formatSlotTime(slot.end) +
          (showCount ? ' · ' + slot.count + '/' + participants + ' available' : ' · everyone available');
        section.appendChild(row);
      });
    }
    target.appendChild(section);
  }

  async function compareSchedules() {
    var target = document.getElementById('connect-results');
    if (!target) return;
    var run = ++connectCompareSequence;
    var printButton = document.getElementById('connect-print');
    if (printButton) printButton.hidden = true;
    var compareButton = document.getElementById('connect-compare');
    if (compareButton) compareButton.disabled = true;
    var includeSelf = document.getElementById('connect-include-self').checked;
    var participants = [];
    if (includeSelf) {
      var current = readSavedCohort();
      if (!current || !current.branch || !current.division) {
        if (compareButton) compareButton.disabled = false;
        target.innerHTML = '<p class="res empty">Open Timetable and choose your cohort before comparing.</p>';
        return;
      }
      participants.push({ label: 'You', group: current });
    }
    document.querySelectorAll('.connect-person').forEach(function (person, index) {
      var select = person.querySelector('[data-connect-group]');
      var group = selectedGroup(select);
      if (group) {
        var name = person.querySelector('[data-person-name]').value.trim();
        participants.push({ label: name || 'Person ' + (index + 1), group: group });
      }
    });
    if (participants.length < 2) {
      if (compareButton) compareButton.disabled = false;
      target.innerHTML = '<p class="res empty">Add at least one other timetable so there is a schedule to compare.</p>';
      return;
    }
    if (participants.length > 30) {
      if (compareButton) compareButton.disabled = false;
      target.innerHTML = '<p class="res empty">Choose up to 30 participants, including your own timetable if selected.</p>';
      return;
    }
    target.innerHTML = '<p class="res empty">Comparing weekly schedules…</p>';
    try {
      var uniqueGroups = [];
      var seen = Object.create(null);
      participants.forEach(function (person) {
        var key = timetableQuery(person.group);
        if (!seen[key]) {
          seen[key] = true;
          uniqueGroups.push({ key: key, label: person.label });
        }
      });

      var schedulesByGroup = Object.create(null);
      for (var offset = 0; offset < uniqueGroups.length; offset += 6) {
        var batch = uniqueGroups.slice(offset, offset + 6);
        target.textContent = 'Loading schedules ' + Math.min(offset + batch.length, uniqueGroups.length) + ' of ' + uniqueGroups.length + '…';
        var loaded = await Promise.all(batch.map(function (item) {
          return window.CampusSyncBridge.request(item.key);
        }));
        if (run !== connectCompareSequence || document.getElementById('connect-results') !== target) return;
        loaded.forEach(function (entries, batchIndex) {
          var group = batch[batchIndex];
          if (!entries || !entries.length) {
            throw new Error('No published schedule rows were found for ' + group.label + '. It cannot be counted as free.');
          }
          entries.forEach(function (entry) {
            var start = minutes(entry.start_time);
            var end = minutes(entry.end_time);
            if (!connectDays.some(function (day) { return day.toLowerCase() === String(entry.day_of_week || '').toLowerCase(); }) ||
              !Number.isFinite(start) || !Number.isFinite(end) || end <= start) {
              throw new Error(group.label + ' has a class with missing or invalid time details. No free-time suggestions were made.');
            }
          });
          schedulesByGroup[group.key] = entries;
        });
      }

      if (run !== connectCompareSequence || document.getElementById('connect-results') !== target) return;
      var schedules = participants.map(function (person) { return schedulesByGroup[timetableQuery(person.group)]; });
      var commonSlots = [];
      var majoritySlots = [];
      var majorityThreshold = Math.floor(participants.length / 2) + 1;
      connectDays.forEach(function (day) {
        for (var start = 8 * 60; start + 60 <= 20 * 60; start += 60) {
          var availableCount = schedules.reduce(function (count, entries) {
            var busy = entries.some(function (entry) {
              if (String(entry.day_of_week || '').toLowerCase() !== day.toLowerCase()) return false;
              return minutes(entry.start_time) < start + 60 && minutes(entry.end_time) > start;
            });
            return count + (busy ? 0 : 1);
          }, 0);
          if (availableCount === participants.length) {
            commonSlots.push({ day: day, start: start, end: start + 60, count: availableCount });
          } else if (availableCount >= majorityThreshold) {
            majoritySlots.push({ day: day, start: start, end: start + 60, count: availableCount });
          }
        }
      });

      target.innerHTML = '';
      var heading = document.createElement('div');
      heading.className = 'connect-result-heading';
      var title = document.createElement('h3');
      title.textContent = commonSlots.length ? 'Times everyone can make' : 'Best times for your group';
      var names = document.createElement('p');
      names.textContent = participants.length + ' participants · ' + participants.map(function (person) { return person.label; }).join(' · ');
      heading.append(title, names);
      target.appendChild(heading);
      if (!commonSlots.length && !majoritySlots.length) {
        var none = document.createElement('p');
        none.className = 'res empty';
        none.textContent = 'No one-hour window is free for a majority of this group between 8:00 AM and 8:00 PM. Try a different mix of schedules.';
        target.appendChild(none);
      } else {
        appendAvailabilitySection(target, 'Everyone available · ' + participants.length + '/' + participants.length, commonSlots, participants.length, false);
        appendAvailabilitySection(target, 'Majority available · at least ' + majorityThreshold + '/' + participants.length, majoritySlots, participants.length, true);
      }
      if (printButton) printButton.hidden = false;
      if (compareButton) compareButton.disabled = false;
    } catch (error) {
      if (run !== connectCompareSequence || document.getElementById('connect-results') !== target) return;
      target.textContent = error.message || 'Could not compare these timetable feeds.';
      if (compareButton) compareButton.disabled = false;
    }
  }

  function studyPlanKey() {
    var session = window.CampusSyncAuth && window.CampusSyncAuth.getSession();
    var userId = session && session.user && session.user.id;
    return userId ? 'cs_study_plan_' + userId : 'cs_study_plan_device';
  }

  function readStudyPlan() {
    try {
      var value = JSON.parse(localStorage.getItem(studyPlanKey()) || '[]');
      return Array.isArray(value) ? value : [];
    } catch (error) {
      return [];
    }
  }

  function writeStudyPlan(items) {
    try { localStorage.setItem(studyPlanKey(), JSON.stringify(items)); } catch (error) {}
  }

  function renderStudyPlan() {
    var list = document.getElementById('study-plan');
    if (!list) return;
    var items = readStudyPlan().sort(function (a, b) {
      return a.date.localeCompare(b.date) || String(a.time || '').localeCompare(String(b.time || ''));
    });
    list.innerHTML = '';
    if (!items.length) {
      list.innerHTML = '<p class="res empty">No study blocks yet. Add one small focus to begin.</p>';
      return;
    }
    items.forEach(function (item, index) {
      var row = document.createElement('label');
      row.className = 'study-block' + (item.done ? ' is-done' : '');
      var check = document.createElement('input');
      check.type = 'checkbox';
      check.checked = !!item.done;
      check.dataset.studyIndex = String(index);
      check.setAttribute('aria-label', (item.done ? 'Mark incomplete: ' : 'Mark complete: ') + item.topic);
      var content = document.createElement('span');
      var strong = document.createElement('b');
      strong.textContent = item.topic;
      var small = document.createElement('small');
      small.textContent = new Intl.DateTimeFormat(undefined, { weekday: 'short', month: 'short', day: 'numeric' }).format(new Date(item.date + 'T12:00:00')) +
        (item.time ? ' · ' + formatTime(item.time) : '') + ' · ' + item.minutes + ' minutes';
      content.append(strong, small);
      row.append(check, content);
      list.appendChild(row);
    });
  }

  async function suggestStudyTime() {
    var date = document.getElementById('study-date');
    var time = document.getElementById('study-time');
    var duration = document.getElementById('study-minutes');
    var status = document.getElementById('study-suggestion');
    if (!date || !date.value || !time || !duration || !status) return;
    var cohort = readSavedCohort();
    if (!cohort || !cohort.branch || !cohort.division) {
      status.textContent = 'Choose your cohort on the Timetable page first, then try again.';
      return;
    }
    var todayKey = localDateISO();
    if (date.value < todayKey) {
      status.textContent = 'Choose today or a future date for a study suggestion.';
      return;
    }
    status.textContent = 'Checking your timetable…';
    try {
      var entries = await window.CampusSyncBridge.request(timetableQuery(cohort));
      if (!entries.length) {
        status.textContent = 'No classes are listed for this cohort yet. Check your timetable before using a suggested time.';
        return;
      }
      var day = new Intl.DateTimeFormat(undefined, { weekday: 'long' }).format(new Date(date.value + 'T12:00:00')).toLowerCase();
      var startAt = 8 * 60;
      if (date.value === todayKey) {
        var now = new Date();
        startAt = Math.max(startAt, Math.ceil((now.getHours() * 60 + now.getMinutes()) / 30) * 30);
      }
      var length = Number(duration.value);
      var classes = entries.filter(function (entry) {
        return String(entry.day_of_week || '').toLowerCase().slice(0, 3) === day.slice(0, 3);
      });
      var studyBlocks = readStudyPlan().filter(function (item) {
        return item.date === date.value && !item.done && item.time;
      });
      var blockers = classes.concat(studyBlocks);
      var found = null;
      for (var start = startAt; start + length <= 20 * 60; start += 30) {
        var busy = blockers.some(function (item) {
          var itemStart = minutes(item.start_time || item.time);
          var itemEnd = item.end_time ? minutes(item.end_time) : itemStart + Number(item.minutes || 60);
          return itemStart < start + length && itemEnd > start;
        });
        if (!busy) { found = start; break; }
      }
      if (found == null) {
        status.textContent = 'No open ' + length + '-minute block found between 8 am and 8 pm. Try another date or a shorter session.';
        return;
      }
      var hour = Math.floor(found / 60);
      time.value = String(hour).padStart(2, '0') + ':' + String(found % 60).padStart(2, '0');
      var displayTime = new Date();
      displayTime.setHours(hour, found % 60, 0, 0);
      status.textContent = 'A free ' + length + '-minute block starts at ' + new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(displayTime) + '. You can change it before saving.';
    } catch (error) {
      status.textContent = error.message || 'Could not read your timetable. You can still choose a time yourself.';
    }
  }

  function getReminderAudioContext() {
    if (reminderAudioContext) return reminderAudioContext;
    var AudioContextType = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextType) return null;
    try { reminderAudioContext = new AudioContextType(); } catch (error) { return null; }
    return reminderAudioContext;
  }

  function prepareReminderAudio() {
    var context = getReminderAudioContext();
    if (context && context.state === 'suspended') context.resume().catch(function () {});
  }

  function unlockReminderAudioFromGesture() {
    try {
      if (localStorage.getItem('cs_reminder_enabled') === 'true' && localStorage.getItem('cs_reminder_sound') !== 'false') {
        prepareReminderAudio();
      }
    } catch (error) {}
  }

  document.addEventListener('pointerdown', unlockReminderAudioFromGesture, { passive: true });
  document.addEventListener('keydown', unlockReminderAudioFromGesture);

  function playReminderSound(force) {
    try {
      if (!force && localStorage.getItem('cs_reminder_sound') === 'false') return false;
    } catch (error) { if (!force) return false; }
    var context = getReminderAudioContext();
    if (!context) return false;
    var tone = 'chime';
    try { tone = localStorage.getItem('cs_reminder_ringtone') || 'chime'; } catch (error) {}
    var patterns = {
      chime: { notes: [740, 988], gap: .24, duration: .2, gain: .1, wave: 'sine' },
      bell: { notes: [523, 659, 784], gap: .16, duration: .25, gain: .075, wave: 'triangle' },
      'soft-pulse': { notes: [660, 660], gap: .42, duration: .32, gain: .055, wave: 'sine' }
    };
    var pattern = patterns[tone] || patterns.chime;
    var play = function () {
      var start = context.currentTime + .02;
      pattern.notes.forEach(function (frequency, index) {
        var offset = index * pattern.gap;
        var oscillator = context.createOscillator();
        var gain = context.createGain();
        oscillator.type = pattern.wave;
        oscillator.frequency.setValueAtTime(frequency, start + offset);
        gain.gain.setValueAtTime(.0001, start + offset);
        gain.gain.exponentialRampToValueAtTime(pattern.gain, start + offset + .025);
        gain.gain.setValueAtTime(pattern.gain, start + offset + .11);
        gain.gain.exponentialRampToValueAtTime(.0001, start + offset + pattern.duration);
        oscillator.connect(gain);
        gain.connect(context.destination);
        oscillator.start(start + offset);
        oscillator.stop(start + offset + pattern.duration + .01);
        oscillator.addEventListener('ended', function () {
          oscillator.disconnect();
          gain.disconnect();
        }, { once: true });
      });
    };
    if (context.state === 'suspended') context.resume().then(play).catch(function () {});
    else play();
    return true;
  }

  function lectureReminderBanner() {
    var banner = document.getElementById('lecture-alarm-banner');
    if (banner) return banner;
    banner = document.createElement('section');
    banner.id = 'lecture-alarm-banner';
    banner.className = 'lecture-alarm-banner';
    banner.setAttribute('role', 'alert');
    banner.setAttribute('aria-live', 'assertive');
    banner.hidden = true;
    banner.innerHTML = '<div class="lecture-alarm-copy"><p class="page-kicker">CLASS STARTING SOON</p><h2 class="lecture-alarm-title"></h2><p class="lecture-alarm-detail"></p></div>' +
      '<div class="lecture-alarm-actions"><button class="quiet-button" type="button" data-reminder-snooze>Snooze 2 min</button><button class="quiet-button" type="button" data-reminder-dismiss>Dismiss</button></div>';
    document.body.appendChild(banner);
    banner.querySelector('[data-reminder-snooze]').addEventListener('click', function () {
      if (!activeLectureReminder) return;
      var snoozed = {};
      try { snoozed = JSON.parse(localStorage.getItem('cs_reminder_snoozed') || '{}'); } catch (error) {}
      snoozed[activeLectureReminder.key] = Date.now() + 2 * 60 * 1000;
      try { localStorage.setItem('cs_reminder_snoozed', JSON.stringify(snoozed)); } catch (error) {}
      activeLectureReminder = null;
      banner.hidden = true;
      presentLectureReminder();
    });
    banner.querySelector('[data-reminder-dismiss]').addEventListener('click', function () {
      activeLectureReminder = null;
      banner.hidden = true;
      presentLectureReminder();
    });
    return banner;
  }

  function presentLectureReminder() {
    if (activeLectureReminder || !lectureReminderQueue.length) return;
    activeLectureReminder = lectureReminderQueue.shift();
    var banner = lectureReminderBanner();
    banner.querySelector('.lecture-alarm-title').textContent = activeLectureReminder.entry.subject || 'Your next class';
    var detail = [formatTime(activeLectureReminder.entry.start_time)];
    if (activeLectureReminder.entry.slot_type) detail.push(activeLectureReminder.entry.slot_type);
    if (activeLectureReminder.entry.mode) detail.push(activeLectureReminder.entry.mode);
    else if (activeLectureReminder.entry.room && activeLectureReminder.entry.room.toLowerCase() !== 'tba') detail.push(activeLectureReminder.entry.room);
    banner.querySelector('.lecture-alarm-detail').textContent = detail.join(' · ');
    banner.hidden = false;
    playReminderSound(false);
  }

  function reminderDataKey(cohort, date) {
    return timetableQuery(cohort) + '|' + date;
  }

  function reminderChangesQuery(cohort, date) {
    var params = new URLSearchParams({
      start_date: date,
      end_date: date,
      branch: cohort.branch,
      division: cohort.division
    });
    ['campus', 'academic_year', 'term', 'lab_batch', 'language_group'].forEach(function (key) {
      if (cohort[key]) params.set(key, cohort[key]);
    });
    return '/timetable/changes?' + params.toString();
  }

  function reminderStatus(message) {
    var status = document.getElementById('reminder-status');
    if (status && currentRoute() === 'settings') status.textContent = message;
  }

  function ensureReminderData() {
    var cohort = readSavedCohort();
    if (!cohort || !cohort.branch || !cohort.division) {
      reminderStatus('Choose and save your timetable cohort before enabling class reminders.');
      return false;
    }
    if (!window.CampusSyncBridge || typeof window.CampusSyncBridge.request !== 'function') {
      reminderStatus('CampusSync could not connect to the API. Reminders are paused until your schedule can be checked.');
      return false;
    }

    var date = localDateISO();
    var key = reminderDataKey(cohort, date);
    if (reminderDataCacheKey === key && Date.now() - reminderDataFetchedAt < 5 * 60 * 1000) return true;
    if (reminderDataRequest && reminderDataRequestKey === key) return false;
    if (reminderDataRetryKey === key && Date.now() < reminderDataRetryAt) return false;

    var requestToken = { key: key };
    reminderDataRequest = requestToken;
    reminderDataRequestKey = key;
    reminderStatus('Checking today’s timetable and published schedule changes…');
    Promise.all([
      window.CampusSyncBridge.request(timetableQuery(cohort)),
      window.CampusSyncBridge.request(reminderChangesQuery(cohort, date))
    ]).then(function (results) {
      var currentCohort = readSavedCohort();
      if (reminderDataRequest !== requestToken || !currentCohort || reminderDataKey(currentCohort, localDateISO()) !== key) return;
      if (!Array.isArray(results[0]) || !Array.isArray(results[1])) throw new Error('The timetable response had an unexpected format.');
      window.CS_TIMETABLE_ENTRIES = results[0];
      window.CS_SCHEDULE_CHANGES = results[1];
      reminderDataCacheKey = key;
      reminderDataFetchedAt = Date.now();
      reminderDataRetryAt = 0;
      reminderDataRetryKey = '';
      checkLectureReminder();
    }).catch(function () {
      if (reminderDataRequest !== requestToken) return;
      reminderDataRetryAt = Date.now() + 60 * 1000;
      reminderDataRetryKey = key;
      reminderStatus('Today’s timetable and dated changes could not be refreshed. Reminders are paused until the schedule can be checked.');
    }).finally(function () {
      if (reminderDataRequest === requestToken) reminderDataRequest = null;
    });
    return false;
  }

  function reminderIdentity(entry) {
    return entry.id == null
      ? [entry.day_of_week, entry.start_time, entry.subject_code, entry.subject, entry.slot_type, entry.room].join('|')
      : String(entry.id);
  }

  function reminderEntryKey(date, entry) {
    return date + '|' + reminderIdentity(entry);
  }

  function reminderTypeLead(type, defaultLead) {
    var preference = readReminderTypePreferences()[type] || 'default';
    if (preference === 'off') return 0;
    if (preference === 'default') return defaultLead;
    var lead = Number(preference);
    return Number.isFinite(lead) && lead > 0 ? lead : defaultLead;
  }

  function applyReminderScheduleChanges(entries, changes, date, day) {
    var warnings = [];
    var suppressed = Object.create(null);
    var activeChanges = (Array.isArray(changes) ? changes : []).filter(function (change) {
      return change && change.is_active !== false && String(change.effective_from || '') <= date && String(change.effective_to || change.effective_from || '') >= date;
    });
    if (activeChanges.some(function (change) { return change.change_type === 'Holiday' || change.change_type === 'SpecialSchedule'; })) {
      return { entries: [], suppressed: suppressed, paused: true, warnings: warnings };
    }

    var todaysEntries = (Array.isArray(entries) ? entries : []).filter(function (entry) {
      return String(entry.day_of_week || '').toLowerCase().slice(0, 3) === day.slice(0, 3);
    }).map(function (entry) {
      var copy = Object.assign({}, entry);
      copy._baseStartTime = entry.start_time;
      copy._baseRoom = entry.room;
      return copy;
    });

    activeChanges.forEach(function (change) {
      if (['Cancellation', 'RoomChange', 'TimeChange', 'OnlineSession'].indexOf(change.change_type) === -1) return;
      var targetCode = String(change.subject_code || '').trim().toLowerCase();
      var targetSubject = String(change.subject || '').trim().toLowerCase();
      var targetType = String(change.slot_type || '').trim().toLowerCase();
      var targetOldStart = String(change.old_start_time || '').trim();
      var targetOldRoom = String(change.old_room || '').trim().toLowerCase();
      var candidates = todaysEntries.filter(function (entry) {
        if (targetCode) {
          if (String(entry.subject_code || '').trim().toLowerCase() !== targetCode) return false;
        } else if (targetSubject && String(entry.subject || '').trim().toLowerCase() !== targetSubject) return false;
        if (targetType && String(entry.slot_type || '').trim().toLowerCase() !== targetType) return false;
        if (targetOldStart && entry.start_time !== targetOldStart && entry._baseStartTime !== targetOldStart) return false;
        if (targetOldRoom && String(entry.room || '').trim().toLowerCase() !== targetOldRoom && String(entry._baseRoom || '').trim().toLowerCase() !== targetOldRoom) return false;
        return true;
      });
      if (!candidates.length) {
        warnings.push(change.title || 'A dated schedule change');
        return;
      }
      if (candidates.length !== 1) {
        candidates.forEach(function (entry) { suppressed[reminderEntryKey(date, entry)] = true; });
        warnings.push(change.title || 'A dated schedule change');
        return;
      }
      var target = candidates[0];
      if (change.change_type === 'Cancellation') {
        todaysEntries = todaysEntries.filter(function (entry) { return entry !== target; });
        return;
      }
      if (change.change_type === 'RoomChange' && change.room) target.room = change.room;
      if (change.change_type === 'TimeChange' && change.start_time && change.end_time) {
        target.start_time = change.start_time;
        target.end_time = change.end_time;
      }
      if (change.change_type === 'OnlineSession' && change.mode) target.mode = change.mode;
    });
    return { entries: todaysEntries, suppressed: suppressed, paused: false, warnings: warnings };
  }

  function checkLectureReminder() {
    try {
      if (localStorage.getItem('cs_reminder_enabled') !== 'true') return;
      var cohort = readSavedCohort();
      var date = localDateISO();
      if (!cohort || !cohort.branch || !cohort.division) {
        ensureReminderData();
        return;
      }
      if (!ensureReminderData()) return;
      if (reminderDataCacheKey !== reminderDataKey(cohort, date)) return;

      var now = new Date();
      var day = new Intl.DateTimeFormat('en-US', { weekday: 'long' }).format(now).toLowerCase();
      var currentMinutes = now.getHours() * 60 + now.getMinutes() + now.getSeconds() / 60;
      var parsedLead = Number(localStorage.getItem('cs_reminder_lead') || 5);
      var defaultLead = Number.isFinite(parsedLead) && parsedLead > 0 ? parsedLead : 5;
      var schedule = applyReminderScheduleChanges(window.CS_TIMETABLE_ENTRIES, window.CS_SCHEDULE_CHANGES, date, day);
      if (schedule.paused) {
        reminderStatus('A holiday or special schedule applies today. Regular timetable reminders are paused.');
        return;
      }
      if (schedule.warnings.length) {
        reminderStatus('A dated class change could not be matched safely. Any ambiguous matches are excluded; other classes remain active.');
      } else if (!schedule.entries.length) {
        reminderStatus('No classes are listed for your cohort today, so no class alarm is scheduled.');
      } else {
        reminderStatus('Today’s schedule and published changes are checked. Reminder timing is active for your class types.');
      }

      var sent = JSON.parse(localStorage.getItem('cs_reminder_sent') || '{}');
      var snoozed = JSON.parse(localStorage.getItem('cs_reminder_snoozed') || '{}');
      [sent, snoozed].forEach(function (store) {
        Object.keys(store).forEach(function (key) {
          if (key.slice(0, 10) !== date) delete store[key];
        });
      });
      schedule.entries.forEach(function (entry) {
        var key = reminderEntryKey(date, entry);
        if (schedule.suppressed[key]) return;
        var lead = reminderTypeLead(entry.slot_type, defaultLead);
        if (!lead) return;
        var remaining = minutes(entry.start_time) - currentMinutes;
        if (remaining > lead || remaining <= 0) return;
        var snoozeAt = Number(snoozed[key] || 0);
        if (sent[key] && (!snoozeAt || Date.now() < snoozeAt)) return;
        if (snoozeAt && Date.now() >= snoozeAt) delete snoozed[key];
        if (document.visibilityState === 'visible') {
          sent[key] = true;
          lectureReminderQueue.push({ key: key, entry: entry });
          presentLectureReminder();
        } else if ('Notification' in window && Notification.permission === 'granted') {
          try {
            var detail = [formatTime(entry.start_time)];
            if (entry.mode) detail.push(entry.mode);
            else if (entry.room && entry.room.toLowerCase() !== 'tba') detail.push(entry.room);
            var notification = new Notification('Coming up: ' + (entry.subject || 'class'), {
              body: detail.join(' · '),
              tag: key,
              silent: localStorage.getItem('cs_reminder_sound') === 'false'
            });
            notification.onclick = function () { window.focus(); };
            sent[key] = true;
          } catch (error) {}
        }
      });
      localStorage.setItem('cs_reminder_sent', JSON.stringify(sent));
      localStorage.setItem('cs_reminder_snoozed', JSON.stringify(snoozed));
    } catch (error) {}
  }

  document.addEventListener('submit', function (event) {
    if (event.target.id !== 'study-form') return;
    event.preventDefault();
    var topic = document.getElementById('study-topic');
    var date = document.getElementById('study-date');
    var time = document.getElementById('study-time');
    var duration = document.getElementById('study-minutes');
    if (!topic.value.trim() || !date.value) return;
    var items = readStudyPlan();
    items.push({ topic: topic.value.trim(), date: date.value, time: time.value, minutes: Number(duration.value), done: false });
    writeStudyPlan(items);
    event.target.reset();
    date.value = localDateISO();
    duration.value = '45';
    renderStudyPlan();
    document.getElementById('study-topic').focus();
  });

  document.addEventListener('submit', function (event) {
    if (event.target.id !== 'pulse-survey-form') return;
    event.preventDefault();
    submitPulse(event.target);
  });

  document.addEventListener('change', function (event) {
    if (event.target.id === 'connect-include-self' || event.target.matches('[data-connect-group]')) {
      updateConnectRoster();
      invalidateConnectComparison();
    }
    if (event.target.matches('[data-study-index]')) {
      var items = readStudyPlan();
      var item = items[Number(event.target.dataset.studyIndex)];
      if (item) item.done = event.target.checked;
      writeStudyPlan(items);
      renderStudyPlan();
    }
    if (event.target.id === 'study-date' || event.target.id === 'study-minutes') {
      var studyTime = document.getElementById('study-time');
      var studyStatus = document.getElementById('study-suggestion');
      if (studyTime) studyTime.value = '';
      if (studyStatus) studyStatus.textContent = 'Suggestions check your imported classes and unfinished study blocks.';
    }
  });

  document.addEventListener('click', function (event) {
    var withdrawPulseButton = event.target.closest('#pulse-withdraw');
    if (withdrawPulseButton) {
      withdrawPulse();
      return;
    }
    var materialButton = event.target.closest('[data-material-id]');
    if (materialButton) {
      var resource = materialResourceById[materialButton.dataset.materialId];
      if (!resource || !window.CampusSyncBridge) return;
      var originalLabel = materialButton.textContent;
      materialButton.disabled = true;
      materialButton.textContent = resource.mime_type === 'application/pdf' ? 'Opening…' : 'Preparing download…';
      window.CampusSyncBridge.openMaterial(resource, { openInTab: resource.mime_type === 'application/pdf' }).catch(function (error) {
        var message = document.createElement('p');
        message.className = 'study-resource-error';
        message.setAttribute('role', 'status');
        message.textContent = error.message || 'This material could not be opened.';
        materialButton.closest('.study-resource-card')?.appendChild(message);
      }).finally(function () {
        materialButton.disabled = false;
        materialButton.textContent = originalLabel;
      });
      return;
    }
    var courseOption = event.target.closest('[data-course-code]');
    if (courseOption && studySyllabusCatalog) {
      var selectedCourse = studySyllabusCatalog.courses.find(function (course) {
        return course.course_code === courseOption.dataset.courseCode;
      });
      if (selectedCourse) {
        setSelectedStudyCourse(selectedCourse);
        if (event.detail > 0 && window.matchMedia('(max-width: 760px)').matches) {
          var detail = document.getElementById('study-course-detail');
          var reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
          if (detail) detail.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
        }
      }
      return;
    }
    var materialTab = event.target.closest('[data-study-tab]');
    if (materialTab) {
      activateStudyMaterialTab(materialTab.dataset.studyTab, true);
      return;
    }
    if (event.target.id === 'study-filter-reset') {
      var query = document.getElementById('study-material-query');
      var semester = document.getElementById('study-semester-filter');
      var group = document.getElementById('study-module-filter');
      if (query) query.value = '';
      if (semester) semester.value = 'all';
      if (group) group.value = 'all';
      renderStudySyllabus(studySyllabusCatalog);
      if (query) query.focus();
      return;
    }
    if (event.target.id === 'study-clear') {
      writeStudyPlan(readStudyPlan().filter(function (item) { return !item.done; }));
      renderStudyPlan();
    }
    if (event.target.id === 'study-suggest') suggestStudyTime();
    if (event.target.id === 'study-material-retry') loadStudySyllabus();
    if (event.target.id === 'settings-logout') {
      var logout = document.getElementById('d-out');
      if (logout) logout.click();
    }
    if (event.target.id === 'theme-settings') {
      var theme = document.getElementById('app-theme-toggle');
      if (theme) theme.click();
    }
    if (event.target.id === 'connect-add-person') {
      var people = document.getElementById('connect-people');
      var includeSelf = document.getElementById('connect-include-self');
      var maxPeerRows = includeSelf && includeSelf.checked ? 29 : 30;
      if (people && people.querySelectorAll('.connect-person').length < maxPeerRows) {
        var person = document.createElement('div');
        person.className = 'connect-person';
        person.innerHTML = '<label>Name (optional)<input type="text" data-person-name placeholder="e.g. Aryan" maxlength="60"></label>' +
          '<label>Timetable<select data-connect-group><option value="">Choose a cohort</option></select></label>' +
          '<button type="button" class="connect-remove" aria-label="Remove person">Remove</button>';
        people.appendChild(person);
        setCohortOptions(person.querySelector('[data-connect-group]'));
      }
      updateConnectRoster();
      invalidateConnectComparison();
    }
    if (event.target.id === 'connect-compare') compareSchedules();
    if (event.target.id === 'connect-print') window.print();
    if (event.target.id === 'reminder-test-sound') {
      prepareReminderAudio();
      var testSoundStatus = document.getElementById('reminder-status');
      if (playReminderSound(true)) {
        if (testSoundStatus) testSoundStatus.textContent = 'Playing a short reminder tone. If you cannot hear it, check your device volume.';
      } else if (testSoundStatus) {
        testSoundStatus.textContent = 'Sound playback is not available in this browser. In-app reminder banners will still appear.';
      }
    }
    var removePerson = event.target.closest('.connect-remove');
    if (removePerson) {
      var group = removePerson.closest('.connect-person');
      if (group) group.remove();
      updateConnectRoster();
      invalidateConnectComparison();
    }
  });

  document.addEventListener('change', async function (event) {
    if (event.target.id === 'reminder-lead') {
      try { localStorage.setItem('cs_reminder_lead', event.target.value); } catch (error) {}
      document.querySelectorAll('.reminder-type-grid select').forEach(function (select) {
        var defaultOption = select.querySelector('option[value="default"]');
        if (defaultOption) defaultOption.textContent = 'Use overall default (' + event.target.value + ' min)';
      });
      checkLectureReminder();
      return;
    }
    if (event.target.matches('[data-reminder-type]')) {
      var preferences = readReminderTypePreferences();
      preferences[event.target.dataset.reminderType] = reminderTypeLeads.indexOf(event.target.value) !== -1
        ? event.target.value
        : 'default';
      try { localStorage.setItem('cs_reminder_types', JSON.stringify(preferences)); } catch (error) {}
      checkLectureReminder();
      return;
    }
    if (event.target.id === 'reminder-ringtone') {
      try { localStorage.setItem('cs_reminder_ringtone', event.target.value); } catch (error) {}
      reminderStatus('Ringtone saved. Use Preview sound to hear it.');
      return;
    }
    if (event.target.id === 'reminder-sound') {
      try { localStorage.setItem('cs_reminder_sound', String(event.target.checked)); } catch (error) {}
      var soundStatus = document.getElementById('reminder-status');
      if (soundStatus) soundStatus.textContent = event.target.checked
        ? 'Sound is on. The alarm plays while CampusSync is open in the foreground; browser notifications may appear in another tab.'
        : 'Sound is off. In-app reminder banners will still appear while CampusSync is open in the foreground.';
      if (event.target.checked) prepareReminderAudio();
      return;
    }
    if (event.target.id !== 'reminder-enabled') return;
    var reminderStatus = document.getElementById('reminder-status');
    if (event.target.checked) {
      if (document.getElementById('reminder-sound')?.checked) prepareReminderAudio();
      try { localStorage.setItem('cs_reminder_enabled', 'true'); } catch (error) {}
      if ('Notification' in window && Notification.permission === 'default') {
        try { await Notification.requestPermission(); } catch (error) {}
      }
      if (reminderStatus) {
        if (!('Notification' in window)) {
          reminderStatus.textContent = 'Reminders are on. In-app alerts and sound work while CampusSync is open in the foreground; this browser does not support system notifications.';
        } else if (Notification.permission === 'denied') {
          reminderStatus.textContent = 'Reminders are on. In-app alerts and sound work while CampusSync is open in the foreground; allow notifications in browser settings for alerts in another tab.';
        } else if (Notification.permission === 'granted') {
          reminderStatus.textContent = 'Reminders are on. In-app alerts and sound work while CampusSync is open in the foreground; system notifications can appear when you switch tabs.';
        } else {
          reminderStatus.textContent = 'Reminders are on. In-app alerts and sound work while CampusSync is open in the foreground. You can enable system notifications in browser settings.';
        }
      }
    } else {
      try { localStorage.setItem('cs_reminder_enabled', 'false'); } catch (error) {}
      activeLectureReminder = null;
      lectureReminderQueue = [];
      var alarmBanner = document.getElementById('lecture-alarm-banner');
      if (alarmBanner) alarmBanner.hidden = true;
      if (reminderStatus) reminderStatus.textContent = 'Reminders are off.';
    }
    checkLectureReminder();
  });

  document.addEventListener('input', function (event) {
    if (event.target.id === 'teacher-query') renderTeacherResults();
    if (event.target.matches('[data-person-name]')) invalidateConnectComparison();
    if (event.target.id === 'study-material-query') renderStudySyllabus(studySyllabusCatalog);
    if (event.target.id === 'opportunity-query') renderScholarships();
  });

  document.addEventListener('keydown', function (event) {
    var currentTab = event.target.closest('[data-study-tab]');
    if (!currentTab) return;
    var tabs = Array.from(document.querySelectorAll('[data-study-tab]'));
    var index = tabs.indexOf(currentTab);
    var nextIndex = index;
    if (event.key === 'ArrowRight') nextIndex = (index + 1) % tabs.length;
    else if (event.key === 'ArrowLeft') nextIndex = (index - 1 + tabs.length) % tabs.length;
    else if (event.key === 'Home') nextIndex = 0;
    else if (event.key === 'End') nextIndex = tabs.length - 1;
    else return;
    event.preventDefault();
    activateStudyMaterialTab(tabs[nextIndex].dataset.studyTab, true);
  });

  document.addEventListener('change', function (event) {
    if (event.target.id === 'exam-show-past') {
      renderExamSchedules(window.CS_EXAM_SCHEDULES || []);
    }
    if (event.target.id === 'study-mobile-course-select' && studySyllabusCatalog) {
      var mobileCourse = studySyllabusCatalog.courses.find(function (course) {
        return course.course_code === event.target.value;
      });
      if (mobileCourse) {
        setSelectedStudyCourse(mobileCourse);
        var mobileDetail = document.getElementById('study-course-detail');
        var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        if (mobileDetail) mobileDetail.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
      }
    }
    if (event.target.id === 'study-semester-filter' || event.target.id === 'study-module-filter') {
      renderStudySyllabus(studySyllabusCatalog);
    }
    if (event.target.id === 'opportunity-provider') renderScholarships();
  });

  window.addEventListener('campussync:timetable-loaded', function (event) {
    var entries = event.detail || [];
    updateToday(entries);
    if (currentRoute() === 'timetable' && window.CS_TIMETABLE_VIEW === 'week') renderWeek(entries);
    if (currentRoute() === 'teachers') renderTeacherResults();
    checkLectureReminder();
  });

  document.addEventListener('visibilitychange', checkLectureReminder);

  window.setInterval(checkLectureReminder, 15000);

  window.CampusSyncApp = {
    render: render,
    currentRoute: currentRoute
  };
})();
