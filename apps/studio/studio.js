"use strict";
/* Q1 Research Studio. English first; Bangla from the language menu. Text is set with textContent only, so file
   contents and manuscript text can never run as code on this page. */
const TOKEN = new URLSearchParams(location.search).get("token") || "";
const LANG_PARAM = new URLSearchParams(location.search).get("lang");
if (LANG_PARAM === "en" || LANG_PARAM === "bn") localStorage.setItem("ros_lang", LANG_PARAM);
history.replaceState(null, "", location.pathname + "?token=" + encodeURIComponent(TOKEN) + location.hash);

// ------------------------------------------------------------------ words (English is the main language)
const T = {
  en: {
    brand_sub: "Q1 Research OS", project: "Project", language: "Language", refresh: "Refresh", stop: "Stop", close: "Close",
    g_work: "Your research", g_tools: "Toolbox", g_app: "App",
    gb_title: "Guidance for this stage", gb_now: "Do now (you)", gb_sys: "The system and your AI do", gb_judge: "Needs your judgement",
    step0_btn: "Connect a brain", signed_in: "signed in", sign_in_unknown: "sign-in not detected",
    cp_paused: "Paused — Brain Quota Exhausted", cp_stopped: "Stopped — the brain reported an error", cp_running: "A brain is working",
    cp_finished: "Last brain run finished", cp_window: "A brain is working in its own window",
    cp_intro: "Progress is saved: the project files and the checkpoint keep what was done. Continue from the same point:",
    cp_resume: "Resume with the same brain", cp_switch: "Switch brain and continue", cp_clear: "Dismiss", cp_reason: "Reason",
    cp_stage: "Stage", cp_when: "Saved",
    p_home: "Home", p_journey: "Journey", p_assistant: "AI assistant", p_checks: "Checks", p_approvals: "Approvals",
    p_tools: "Tools", p_activity: "Activity", p_projects: "Projects", p_settings: "Settings", p_help: "Help", p_report: "Report a problem",
    c_home: "What to do now, and what comes next", c_journey: "All 13 stages, from idea to revision",
    c_assistant: "Connect Antigravity, Claude Code, Codex or OpenCode", c_checks: "What blocks progress, grouped by fix",
    c_approvals: "Decisions only you can make", c_tools: "Every OS command, as a form", c_activity: "Running jobs and logged runs",
    c_projects: "Open, create or switch projects", c_settings: "Keys, tools, privacy and shortcuts", c_help: "Guide, words and answers",
    c_report: "Save a scrubbed description of a problem",
    stage_of: "Stage {n} of {total}", next_step: "Your next step", who_ai: "AI assistant does this", who_you: "You do this",
    you_do: "What you do", ai_does: "What the AI assistant does", done_when: "Done when", if_skip: "If you skip it",
    btn_give_ai: "Give this task to my AI", btn_check_stage: "Check this stage", btn_see_problems: "See the problems",
    btn_approve_go: "Go to approval", btn_open_sub: "Open the submission folder", passed_n: "stages passed",
    last_check: "Last check", never_checked: "Not checked yet. Press 'Check this stage' to see where you stand.",
    problems_n: "{n} problem(s) to fix", no_problems: "No saved problems for this stage.",
    after_this: "After this", all_done_t: "All stages passed", all_done: "The package is ready. You submit it on the journal's website yourself: the OS never submits.",
    step_fix: "The last check found problems. Give them to your AI assistant, or fix them yourself, then check again.",
    step_work: "Your AI assistant works on this stage. When it says it is done, check the stage.",
    step_approve: "Run the check. When it passes, this stage needs your personal approval.",
    open: "Open", show_folder: "Show in folder", view: "View", hide: "Hide", copy: "Copy", copied: "Copied",
    copy_task: "Copy as AI task", playbook: "Playbook (full instructions for the AI)", key_files: "Key files",
    missing: "missing", found: "found", items_n: "{n} file(s)", stage_actions: "Actions for this stage",
    ask_ai_stage: "Ask AI to do this stage", approve_stage: "Approve this stage",
    a_how: "How to connect your AI", a_s1: "Pick your assistant", a_s1d: "Installed tools are found automatically.",
    a_s2: "Open the project in it", a_s2d: "It reads the project rules (AGENTS.md, CLAUDE.md, GEMINI.md) by itself.",
    a_s3: "Give it the task", a_s3d: "The task below is written for the current stage, with its problems.",
    installed: "Installed", not_installed: "Not installed", get_it: "How to get it", open_project: "Open project",
    run_bg: "Run in background", reads: "Reads", rules_ok: "Rule file present", rules_missing: "Rule file missing",
    skills_ok: "Skills installed", skills_missing: "Skills not installed", task: "Task for the assistant",
    task_hint: "You can edit it. It always ends with the safety rules: the AI never approves and never edits ledgers.",
    extra: "Anything to add for the AI? (optional)", rebuild: "Rebuild task", for_stage: "For stage",
    old_way: "Before: two terminals", old_way_d: "One terminal for the AI, one for you to type rosctl commands and approvals.",
    new_way: "Now: one Studio", new_way_d: "The AI works in its own window. You check, run tools and approve from here.",
    bg_note: "Background runs use the permissions you set in that tool. Output appears in Activity.",
    ide_copied: "Opened. The task is on your clipboard: paste it into the agent panel.",
    opened: "Opened in a new window.", checks_saved: "Problems from the last check", run_full: "Check this stage now",
    run_live: "Preview without saving", reader: "Reader checks", reader_d: "What an editor sees: internal codes, workflow words, long paragraphs, words inside figures.",
    one_verifier: "Run one verifier", run: "Run", warnings: "Warnings (do not block)", blockers: "Problems",
    pass_live: "All checks pass for this stage.", fix_by_hand: "Fix by hand", checking: "Checking… this can take a minute on a big project.",
    ap_intro: "An approval is your personal sign-off. The app prepares everything; you confirm in a small secure window by typing one sentence. That window is what proves a human decided, so an AI assistant cannot approve for you.",
    approved: "Approved", needs_you: "Needs you", not_yet: "Not reached yet", stale: "Changed since: approve again",
    checklist: "You will confirm", packet: "Review packet", make_packet: "Prepare packet", approve_secure: "Approve in secure window",
    other_decisions: "Other decisions only you can make", open_window: "Open secure window",
    window_opened: "A secure window opened. Answer its questions there. Come back and press Refresh when done.",
    t_everyday: "Everyday", t_proposal: "Proposal", t_literature: "Literature", t_data: "Data", t_analysis: "Analysis",
    t_writing: "Writing and submission", t_records: "Records", t_setup: "Setup",
    network: "internet", careful: "Careful: changes stages", browse: "Browse…", started: "Started", jobs: "Jobs (this session)",
    no_jobs: "No jobs yet. Start one from Tools, Checks or Home.", runs: "Logged runs (from RUN_LOG)", no_runs: "No logged runs yet.",
    finished_ok: "Finished", finished_bad: "Finished with problems", running: "Running",
    recent: "Recent projects", new_project: "New project", open_existing: "Open an existing project",
    no_recent: "No projects yet. Create one or open a folder.", path: "Folder", open_btn: "Open", forget: "Forget",
    name: "Project name", location: "Create it inside", track_t: "How are you starting?",
    track_a: "Track A: I have an idea", track_a_d: "Start from a short brief. The literature stage comes first; the AI helps you write the proposal later.",
    track_b: "Track B: I have a proposal", track_b_d: "Bring your written proposal. An independent review suggests changes before you approve it.",
    domain: "Field (domain pack)", create: "Create project", current: "Current", stage_now: "Now at: {s}",
    s_lang: "Language", s_lang_d: "English is the main language. Bangla is available everywhere in the app.",
    s_keys: "Accounts and keys", s_keys_d: "Stored on this computer only, outside every project. Leave a box empty to remove a value.",
    save: "Save", saved: "Saved", s_hermes: "Problem reports (Hermes)", s_hermes_d: "Off by default. When on, you can save scrubbed problem reports on this computer. Nothing is ever sent.",
    on: "On", off: "Off", s_tools: "Installed tools", s_shortcut: "Desktop shortcut", s_shortcut_d: "Start the Studio with a double-click, no terminal needed.",
    make_shortcut: "Create shortcut", s_about: "About", tool_ok: "installed", tool_missing: "missing", tool_service: "online service",
    h_start: "Getting started (5 steps)", h_words: "Words used in the app", h_faq: "Questions", h_safety: "How your work stays safe",
    h1: "Create or open a project (Projects).", h2: "Connect your AI assistant (AI assistant) and give it the task for the stage.",
    h3: "When the AI says it is done, press 'Check this stage' (Home).", h4: "Fix the problems the check lists, or give them back to the AI.",
    h5: "When a stage needs you, approve it in the secure window (Approvals). Repeat until submission.",
    safety1: "The AI cannot approve: approvals need a person typing in a separate window.",
    safety2: "Ledgers and the stage record are written only by the OS, and every record is chained by fingerprints.",
    safety3: "The app runs on this computer only, with a secret link. Other web pages cannot talk to it.",
    safety4: "The OS never submits to a journal. You do that yourself.",
    r_intro: "Hermes keeps only the shape of a problem (codes, check, message). It removes paths, emails, keys and quoted text. You see every character before saving. Nothing is sent: the report stays on this computer.",
    r_blocked: "From the last failed check", r_none: "The project is not blocked right now.", r_own: "Describe a problem in your own words",
    r_msg: "What happened?", r_cmd: "What were you doing? (optional)", preview: "Preview", r_off: "Hermes is off. Turn it on in Settings to save reports.",
    no_project: "No project is open", no_project_d: "Create a new project or open an existing one to begin.",
    go_projects: "Go to Projects", confirm_careful: "This action can reset stages. Continue?", yes: "Continue", cancel: "Cancel",
    ago_m: "{n} min ago", ago_h: "{n} h ago", ago_d: "{n} days ago", just_now: "just now",
    who_label: "Who acts", ai_short: "AI assistant", you_short: "You", check_started: "Check started. Watch it in the panel.",
    proposal_note: "The approved proposal text is locked by its fingerprint.",
    loading_project: "Reading your project…", col_when: "When", col_cmd: "Command", col_result: "Result", col_secs: "Seconds", turn_on: "Turn on", turn_off: "Turn off",
    hr_open_brief: "Open Human Review brief", hr_analyse: "Analyse my edits", hr_signoff: "Sign off final manuscript",
    sub_latex: "Build LaTeX", sub_pack: "Build submission pack",
    hl_title: "Hermes Local Learning (always-on, this computer only)",
    hl_desc: "Captures your scrubbed corrections locally and proposes versioned rules after repeated patterns. Nothing ever leaves this computer.",
    hl_guidance: "Rule or correction to remember", hl_pattern: "Optional regex anti-pattern", hl_record: "Save local lesson",
    hl_propose: "Refresh proposals", hl_pin: "Pin active rules to this project", hl_pinned: "Rules pinned for mid-study stability",
    hl_proposals: "Rule proposals & active rules", hl_none: "No rule proposals yet (repeat a lesson twice to propose a rule).",
    hl_accept: "Accept in secure window", hl_reject: "Reject", hl_rollback: "Roll back in secure window"
  },
  bn: {
    gb_title: "এই ধাপের নির্দেশনা", gb_now: "এখন করুন (আপনি)", gb_sys: "সিস্টেম আর আপনার AI যা করে", gb_judge: "আপনার বিচার লাগে",
    step0_btn: "একটি brain যুক্ত করুন", signed_in: "sign in করা আছে", sign_in_unknown: "sign in পাওয়া যায়নি",
    cp_paused: "বিরতি — Brain-এর quota শেষ", cp_stopped: "থেমেছে — brain একটি ত্রুটি জানিয়েছে", cp_running: "একটি brain কাজ করছে",
    cp_finished: "শেষ brain-কাজটি শেষ হয়েছে", cp_window: "একটি brain নিজের উইন্ডোতে কাজ করছে",
    cp_intro: "অগ্রগতি সংরক্ষিত: প্রজেক্টের ফাইল আর checkpoint-এ যা হয়েছে তা আছে। একই জায়গা থেকে চালিয়ে যান:",
    cp_resume: "একই brain দিয়ে আবার শুরু", cp_switch: "brain বদলে চালিয়ে যান", cp_clear: "সরিয়ে দিন", cp_reason: "কারণ",
    cp_stage: "ধাপ", cp_when: "সংরক্ষিত",
    brand_sub: "Q1 রিসার্চ OS", project: "প্রজেক্ট", language: "ভাষা", refresh: "রিফ্রেশ", stop: "থামান", close: "বন্ধ",
    g_work: "আপনার গবেষণা", g_tools: "টুলবক্স", g_app: "অ্যাপ",
    p_home: "হোম", p_journey: "যাত্রাপথ", p_assistant: "AI সহকারী", p_checks: "যাচাই", p_approvals: "অনুমোদন",
    p_tools: "টুল", p_activity: "কার্যক্রম", p_projects: "প্রজেক্ট", p_settings: "সেটিংস", p_help: "সাহায্য", p_report: "সমস্যা জানান",
    c_home: "এখন কী করবেন, আর এরপর কী", c_journey: "আইডিয়া থেকে সংশোধন পর্যন্ত ১৩টি ধাপ",
    c_assistant: "Antigravity, Claude Code, Codex বা OpenCode যুক্ত করুন", c_checks: "কী আটকে আছে, সমাধান অনুযায়ী সাজানো",
    c_approvals: "যে সিদ্ধান্ত শুধু আপনিই নিতে পারেন", c_tools: "OS-এর প্রতিটি command, ফর্ম হিসেবে", c_activity: "চলমান কাজ আর লগ করা রান",
    c_projects: "প্রজেক্ট খুলুন, তৈরি করুন বা বদলান", c_settings: "Key, টুল, গোপনীয়তা আর শর্টকাট", c_help: "নির্দেশিকা, শব্দ আর উত্তর",
    c_report: "একটি সমস্যার পরিষ্কার-করা বিবরণ সেভ করুন",
    stage_of: "{total}টির মধ্যে ধাপ {n}", next_step: "আপনার পরের ধাপ", who_ai: "এটি AI সহকারী করবে", who_you: "এটি আপনি করবেন",
    you_do: "আপনি যা করবেন", ai_does: "AI সহকারী যা করবে", done_when: "কখন শেষ", if_skip: "বাদ দিলে কী হয়",
    btn_give_ai: "কাজটি আমার AI-কে দিন", btn_check_stage: "এই ধাপ check করুন", btn_see_problems: "সমস্যাগুলো দেখুন",
    btn_approve_go: "অনুমোদনে যান", btn_open_sub: "Submission ফোল্ডার খুলুন", passed_n: "ধাপ পাস",
    last_check: "শেষ check", never_checked: "এখনও check হয়নি। কোথায় আছেন জানতে 'এই ধাপ check করুন' চাপুন।",
    problems_n: "ঠিক করার মতো {n}টি সমস্যা", no_problems: "এই ধাপের কোনো সংরক্ষিত সমস্যা নেই।",
    after_this: "এরপর", all_done_t: "সব ধাপ পাস", all_done: "প্যাকেজ তৈরি। জার্নালের ওয়েবসাইটে আপনি নিজে জমা দেবেন: OS কখনো জমা দেয় না।",
    step_fix: "শেষ check-এ সমস্যা পাওয়া গেছে। সেগুলো AI সহকারীকে দিন বা নিজে ঠিক করুন, তারপর আবার check করুন।",
    step_work: "AI সহকারী এই ধাপে কাজ করবে। শেষ হয়েছে বললে ধাপটি check করুন।",
    step_approve: "Check চালান। পাস করলে এই ধাপে আপনার নিজের অনুমোদন লাগবে।",
    open: "খুলুন", show_folder: "ফোল্ডারে দেখান", view: "দেখুন", hide: "লুকান", copy: "কপি", copied: "কপি হয়েছে",
    copy_task: "AI-এর কাজ হিসেবে কপি", playbook: "Playbook (AI-এর জন্য পূর্ণ নির্দেশনা)", key_files: "মূল ফাইল",
    missing: "নেই", found: "আছে", items_n: "{n}টি ফাইল", stage_actions: "এই ধাপের কাজ",
    ask_ai_stage: "AI-কে এই ধাপ করতে বলুন", approve_stage: "এই ধাপ অনুমোদন করুন",
    a_how: "আপনার AI কীভাবে যুক্ত করবেন", a_s1: "সহকারী বেছে নিন", a_s1d: "ইনস্টল করা টুল নিজে থেকেই খুঁজে পাওয়া যায়।",
    a_s2: "প্রজেক্টটি তাতে খুলুন", a_s2d: "এটি প্রজেক্টের নিয়ম (AGENTS.md, CLAUDE.md, GEMINI.md) নিজেই পড়ে নেয়।",
    a_s3: "কাজটি দিন", a_s3d: "নিচের কাজটি বর্তমান ধাপ আর তার সমস্যাগুলো নিয়ে লেখা।",
    installed: "ইনস্টল আছে", not_installed: "ইনস্টল নেই", get_it: "কোথায় পাবেন", open_project: "প্রজেক্ট খুলুন",
    run_bg: "পেছনে চালান", reads: "পড়ে", rules_ok: "নিয়মের ফাইল আছে", rules_missing: "নিয়মের ফাইল নেই",
    skills_ok: "Skills ইনস্টল আছে", skills_missing: "Skills ইনস্টল নেই", task: "সহকারীর জন্য কাজ",
    task_hint: "চাইলে বদলাতে পারেন। শেষে সবসময় নিরাপত্তার নিয়ম থাকে: AI কখনো অনুমোদন দেয় না, ledger হাতে বদলায় না।",
    extra: "AI-কে আর কিছু বলবেন? (ঐচ্ছিক)", rebuild: "কাজ আবার তৈরি", for_stage: "কোন ধাপের জন্য",
    old_way: "আগে: দুটি terminal", old_way_d: "একটি AI-এর জন্য, আরেকটিতে আপনি rosctl command আর অনুমোদন লিখতেন।",
    new_way: "এখন: একটি Studio", new_way_d: "AI নিজের উইন্ডোতে কাজ করে। আপনি এখান থেকে check, টুল আর অনুমোদন সামলান।",
    bg_note: "পেছনের রান ওই টুলে আপনার দেওয়া অনুমতি মেনে চলে। Output কার্যক্রম পাতায় দেখা যায়।",
    ide_copied: "খোলা হয়েছে। কাজটি clipboard-এ আছে: agent প্যানেলে পেস্ট করুন।",
    opened: "নতুন উইন্ডোতে খোলা হয়েছে।", checks_saved: "শেষ check-এর সমস্যা", run_full: "এখনই এই ধাপ check করুন",
    run_live: "সেভ না করে দেখুন", reader: "পাঠকের চোখে যাচাই", reader_d: "সম্পাদক যা দেখবেন: অভ্যন্তরীণ কোড, কাজের শব্দ, লম্বা অনুচ্ছেদ, চিত্রের ভেতরের লেখা।",
    one_verifier: "একটি verifier চালান", run: "চালান", warnings: "সতর্কতা (আটকায় না)", blockers: "সমস্যা",
    pass_live: "এই ধাপের সব check পাস করছে।", fix_by_hand: "হাতে ঠিক করুন", checking: "যাচাই হচ্ছে… বড় প্রজেক্টে এক মিনিট লাগতে পারে।",
    ap_intro: "অনুমোদন মানে আপনার নিজের সম্মতি। অ্যাপ সব প্রস্তুত করে; আপনি একটি ছোট নিরাপদ উইন্ডোতে একটি বাক্য লিখে নিশ্চিত করেন। ওই উইন্ডোই প্রমাণ করে যে একজন মানুষ সিদ্ধান্ত নিয়েছেন, তাই AI সহকারী আপনার হয়ে অনুমোদন দিতে পারে না।",
    approved: "অনুমোদিত", needs_you: "আপনার অপেক্ষায়", not_yet: "এখনও আসেনি", stale: "পরে বদলেছে: আবার অনুমোদন করুন",
    checklist: "আপনি যা নিশ্চিত করবেন", packet: "রিভিউ প্যাকেট", make_packet: "প্যাকেট তৈরি", approve_secure: "নিরাপদ উইন্ডোতে অনুমোদন",
    other_decisions: "আর যে সিদ্ধান্ত শুধু আপনিই নিতে পারেন", open_window: "নিরাপদ উইন্ডো খুলুন",
    window_opened: "একটি নিরাপদ উইন্ডো খুলেছে। সেখানে প্রশ্নের উত্তর দিন। শেষ হলে ফিরে এসে রিফ্রেশ চাপুন।",
    t_everyday: "প্রতিদিনের", t_proposal: "প্রস্তাব", t_literature: "সাহিত্য", t_data: "ডেটা", t_analysis: "বিশ্লেষণ",
    t_writing: "লেখা ও জমা", t_records: "রেকর্ড", t_setup: "সেটআপ",
    network: "ইন্টারনেট", careful: "সাবধান: ধাপ বদলায়", browse: "খুঁজুন…", started: "শুরু হয়েছে", jobs: "কাজ (এই সেশনে)",
    no_jobs: "এখনও কোনো কাজ নেই। টুল, যাচাই বা হোম থেকে শুরু করুন।", runs: "লগ করা রান (RUN_LOG থেকে)", no_runs: "এখনও কোনো লগ করা রান নেই।",
    finished_ok: "শেষ হয়েছে", finished_bad: "সমস্যাসহ শেষ", running: "চলছে",
    recent: "সাম্প্রতিক প্রজেক্ট", new_project: "নতুন প্রজেক্ট", open_existing: "আগের একটি প্রজেক্ট খুলুন",
    no_recent: "এখনও কোনো প্রজেক্ট নেই। একটি তৈরি করুন বা ফোল্ডার খুলুন।", path: "ফোল্ডার", open_btn: "খুলুন", forget: "তালিকা থেকে সরান",
    name: "প্রজেক্টের নাম", location: "কোন ফোল্ডারের ভেতরে", track_t: "আপনি কীভাবে শুরু করছেন?",
    track_a: "Track A: আমার একটা আইডিয়া আছে", track_a_d: "ছোট একটি brief থেকে শুরু। আগে সাহিত্য পর্যালোচনা; পরে AI প্রস্তাব লিখতে সাহায্য করে।",
    track_b: "Track B: আমার প্রস্তাব আছে", track_b_d: "লেখা প্রস্তাব নিয়ে আসুন। অনুমোদনের আগে একটি স্বাধীন রিভিউ পরিবর্তনের পরামর্শ দেয়।",
    domain: "বিষয় (domain pack)", create: "প্রজেক্ট তৈরি", current: "বর্তমান", stage_now: "এখন: {s}",
    s_lang: "ভাষা", s_lang_d: "মূল ভাষা ইংরেজি। অ্যাপের সব জায়গায় বাংলাও আছে।",
    s_keys: "অ্যাকাউন্ট আর key", s_keys_d: "শুধু এই কম্পিউটারে, সব প্রজেক্টের বাইরে রাখা হয়। মুছতে ঘর ফাঁকা রেখে সেভ করুন।",
    save: "সেভ", saved: "সেভ হয়েছে", s_hermes: "সমস্যার রিপোর্ট (Hermes)", s_hermes_d: "শুরুতে বন্ধ থাকে। চালু করলে পরিষ্কার-করা সমস্যার রিপোর্ট এই কম্পিউটারে সেভ করতে পারবেন। কিছুই পাঠানো হয় না।",
    on: "চালু", off: "বন্ধ", s_tools: "ইনস্টল করা টুল", s_shortcut: "ডেস্কটপ শর্টকাট", s_shortcut_d: "ডাবল-ক্লিকেই Studio চালু করুন, terminal লাগবে না।",
    make_shortcut: "শর্টকাট তৈরি", s_about: "পরিচিতি", tool_ok: "ইনস্টল আছে", tool_missing: "নেই", tool_service: "অনলাইন সেবা",
    h_start: "শুরু করার ৫টি ধাপ", h_words: "অ্যাপে ব্যবহৃত শব্দ", h_faq: "প্রশ্ন", h_safety: "আপনার কাজ কীভাবে নিরাপদ থাকে",
    h1: "একটি প্রজেক্ট তৈরি করুন বা খুলুন (প্রজেক্ট)।", h2: "AI সহকারী যুক্ত করুন (AI সহকারী) আর ধাপের কাজটি দিন।",
    h3: "AI শেষ বললে 'এই ধাপ check করুন' চাপুন (হোম)।", h4: "Check যে সমস্যাগুলো দেখায় সেগুলো ঠিক করুন, বা AI-কে আবার দিন।",
    h5: "কোনো ধাপে আপনাকে লাগলে নিরাপদ উইন্ডোতে অনুমোদন করুন (অনুমোদন)। জমা দেওয়া পর্যন্ত এভাবে চলুন।",
    safety1: "AI অনুমোদন দিতে পারে না: অনুমোদনে আলাদা উইন্ডোতে একজন মানুষকে লিখতে হয়।",
    safety2: "Ledger আর ধাপের রেকর্ড শুধু OS লেখে, আর প্রতিটি রেকর্ড fingerprint দিয়ে শৃঙ্খলিত।",
    safety3: "অ্যাপটি শুধু এই কম্পিউটারে, একটি গোপন লিংক দিয়ে চলে। অন্য ওয়েব পেজ এর সাথে কথা বলতে পারে না।",
    safety4: "OS কখনো জার্নালে জমা দেয় না। সেটা আপনি নিজে করেন।",
    r_intro: "Hermes সমস্যার শুধু কাঠামো রাখে (কোড, check, বার্তা)। ফাইলের পথ, ইমেইল, key আর উদ্ধৃত লেখা মুছে দেয়। সেভের আগে প্রতিটি অক্ষর আপনি দেখবেন। কিছুই পাঠানো হয় না: রিপোর্ট এই কম্পিউটারেই থাকে।",
    r_blocked: "শেষ ব্যর্থ check থেকে", r_none: "প্রজেক্টটি এখন আটকে নেই।", r_own: "নিজের ভাষায় একটি সমস্যা লিখুন",
    r_msg: "কী হয়েছিল?", r_cmd: "আপনি কী করছিলেন? (ঐচ্ছিক)", preview: "আগে দেখুন", r_off: "Hermes বন্ধ। রিপোর্ট সেভ করতে সেটিংস থেকে চালু করুন।",
    no_project: "কোনো প্রজেক্ট খোলা নেই", no_project_d: "শুরু করতে নতুন প্রজেক্ট তৈরি করুন বা আগেরটি খুলুন।",
    go_projects: "প্রজেক্ট পাতায় যান", confirm_careful: "এই কাজে ধাপ রিসেট হতে পারে। চালিয়ে যাবেন?", yes: "চালিয়ে যান", cancel: "বাতিল",
    ago_m: "{n} মিনিট আগে", ago_h: "{n} ঘণ্টা আগে", ago_d: "{n} দিন আগে", just_now: "এইমাত্র",
    who_label: "কে করবে", ai_short: "AI সহকারী", you_short: "আপনি", check_started: "Check শুরু হয়েছে। প্যানেলে দেখুন।",
    proposal_note: "অনুমোদিত প্রস্তাবের লেখা তার fingerprint দিয়ে লক করা।",
    loading_project: "আপনার প্রজেক্ট পড়া হচ্ছে…", col_when: "কখন", col_cmd: "Command", col_result: "ফল", col_secs: "সেকেন্ড", turn_on: "চালু করুন", turn_off: "বন্ধ করুন",
    hr_open_brief: "হিউম্যান রিভিউ ব্রিফ খুলুন", hr_analyse: "আমার সম্পাদনা বিশ্লেষণ করুন", hr_signoff: "চূড়ান্ত সাইন-অফ করুন",
    sub_latex: "LaTeX তৈরি করুন", sub_pack: "জমা দেওয়ার প্যাকেজ তৈরি",
    hl_title: "Hermes স্থানীয় শিক্ষা (সর্বদা চালু, শুধু এই কম্পিউটারে)",
    hl_desc: "আপনার পরিষ্কার-করা সংশোধনগুলো স্থানীয়ভাবে রাখে এবং একই শিক্ষা বারবার এলে নিয়মের প্রস্তাব দেয়। কিছুই বাইরে পাঠানো হয় না।",
    hl_guidance: "মনে রাখার মতো নিয়ম বা সংশোধন", hl_pattern: "ঐচ্ছিক regex প্যাটার্ন", hl_record: "স্থানীয় শিক্ষা সেভ করুন",
    hl_propose: "প্রস্তাব রিফ্রেশ করুন", hl_pin: "সক্রিয় নিয়ম প্রজেক্টে পিন করুন", hl_pinned: "গবেষণার স্থিরতার জন্য নিয়ম পিন করা আছে",
    hl_proposals: "নিয়মের প্রস্তাব ও সক্রিয় নিয়ম", hl_none: "এখনও কোনো নিয়মের প্রস্তাব নেই (একই শিক্ষা ২ বার হলে প্রস্তাব তৈরি হয়)।",
    hl_accept: "নিরাপদ উইন্ডোতে গ্রহণ", hl_reject: "বাতিল", hl_rollback: "নিরাপদ উইন্ডোতে ফিরিয়ে নিন"
  }
};
let lang = localStorage.getItem("ros_lang") || "en";
const t = (k, vars) => {
  let s = (T[lang] && T[lang][k]) || T.en[k] || k;
  for (const [a, b] of Object.entries(vars || {})) s = s.replace("{" + a + "}", b);
  return s;
};
const L = (obj, key) => (lang === "bn" && obj[key + "_bn"]) || obj[key];

// ------------------------------------------------------------------ small helpers
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k === "on") e.addEventListener("click", v);
    else if (k.startsWith("on:")) e.addEventListener(k.slice(3), v);
    else if (k === "html") throw new Error("no html");
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(Infinity)) if (kid != null && kid !== false) e.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  return e;
}
const ICONS = {
  home: "M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z",
  journey: "M5 4h4v4H5zM15 4h4v4h-4zM10 16h4v4h-4zM7 8v3h10V8M12 11v5",
  assistant: "M12 3a4 4 0 0 1 4 4v1h1a3 3 0 0 1 0 6h-1v1a4 4 0 0 1-8 0v-1H7a3 3 0 0 1 0-6h1V7a4 4 0 0 1 4-4zM10 10h.01M14 10h.01M10 14h4",
  checks: "M9 12l2 2 4-4M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z",
  approvals: "M4 20h16M7 16l-1-5 4 2 2-6 2 6 4-2-1 5z",
  tools: "M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.6 2.6-2.4-.6-.6-2.4z",
  activity: "M3 12h4l3-8 4 16 3-8h4",
  projects: "M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
  settings: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z",
  help: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01",
  report: "M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1zM4 22v-7",
  play: "M6 4l14 8-14 8z", copy: "M9 9h11v11H9zM5 15H4V4h11v1", open: "M14 3h7v7M10 14 21 3M21 14v7H3V3h7",
  lock: "M6 11h12v10H6zM8 11V7a4 4 0 0 1 8 0v4", spark: "M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6",
  search: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.3-4.3", data: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
  doc: "M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8zM14 3v5h5M9 13h6M9 17h6",
  chart: "M4 20V10M10 20V4M16 20v-7M22 20H2", record: "M5 4h14v16H5zM9 8h6M9 12h6M9 16h3", gear: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  everyday: "M12 8v4l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z"
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("class", "i"); svg.setAttribute("fill", "none"); svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.8"); svg.setAttribute("stroke-linecap", "round"); svg.setAttribute("stroke-linejoin", "round");
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", ICONS[name] || ICONS.doc); svg.append(p);
  return svg;
}
async function api(path, body) {
  const opts = {headers: {"X-Ros-Token": TOKEN}};
  if (body !== undefined) { opts.method = "POST"; opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
  const r = await fetch(path, opts);
  let data = {};
  try { data = await r.json(); } catch (e) { data = {error: String(r.status)}; }
  if (!r.ok) throw new Error(data.error || r.status);
  return data;
}
function toast(text, kind) {
  const n = el("div", {class: "toast " + (kind || "")}, text);
  document.getElementById("toasts").append(n);
  setTimeout(() => n.remove(), kind === "bad" ? 7000 : 4000);
}
async function copyText(text, btn) {
  let ok = false;
  try { await navigator.clipboard.writeText(text); ok = true; } catch (e) { ok = (await api("/api/clipboard", {text})).copied; }
  if (btn) { const old = btn.textContent; btn.textContent = t("copied"); setTimeout(() => btn.textContent = old, 1500); }
  else toast(ok ? t("copied") : "Copy failed", ok ? "ok" : "bad");
}
function ago(iso) {
  if (!iso) return "";
  const s = (Date.now() - Date.parse(iso)) / 1000;
  if (!isFinite(s)) return iso;
  if (s < 90) return t("just_now");
  if (s < 3600) return t("ago_m", {n: Math.round(s / 60)});
  if (s < 86400 * 2) return t("ago_h", {n: Math.round(s / 3600)});
  return t("ago_d", {n: Math.round(s / 86400)});
}
function modal(build) {
  const wrap = document.getElementById("modal"), box = document.getElementById("modalBox");
  return new Promise(resolve => {
    const done = v => { wrap.hidden = true; box.replaceChildren(); resolve(v); };
    box.replaceChildren(...build(done));
    wrap.hidden = false;
  });
}
const confirmBox = (title, text) => modal(done => [el("h2", {}, title), el("p", {class: "muted"}, text),
  el("div", {class: "row"}, el("button", {class: "btn", on: () => done(false)}, t("cancel")),
    el("button", {class: "btn primary", on: () => done(true)}, t("yes")))]);

// ------------------------------------------------------------------ state
const S = {ticket: 0, overview: null, guide: null, catalog: null, page: "home", stageSel: null, agentSel: localStorage.getItem("ros_agent") || ""};
const G = (stage) => (S.guide && S.guide.stages[stage] && (S.guide.stages[stage][lang] || S.guide.stages[stage].en)) || {};
const stageTitle = (id) => G(id).title || (S.overview && S.overview.stages.find(s => s.id === id)?.name) || id;
const PAGES = [
  ["g_work"], ["home", "home"], ["journey", "journey"], ["assistant", "assistant"], ["checks", "checks"], ["approvals", "approvals"],
  ["g_tools"], ["tools", "tools"], ["activity", "activity"],
  ["g_app"], ["projects", "projects"], ["settings", "settings"], ["help", "help"], ["report", "report"]
];
const NEEDS_PROJECT = new Set(["home", "journey", "checks", "approvals", "activity", "tools", "assistant"]);

function renderNav() {
  const nav = document.getElementById("nav");
  nav.replaceChildren();
  const ov = S.overview;
  for (const [id, ic] of PAGES) {
    if (!ic) { nav.append(el("div", {class: "group"}, t(id))); continue; }
    const b = el("button", {class: S.page === id ? "on" : "", on: () => go(id)}, icon(ic), el("span", {}, t("p_" + id)));
    if (ov && ov.project) {
      if (id === "checks" && ov.blocked_count) b.append(el("span", {class: "count"}, ov.blocked_count));
      if (id === "approvals" && ov.needs_approval) b.append(el("span", {class: "count you"}, "1"));
    }
    nav.append(b);
  }
}
function applyStatic() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-t]").forEach(n => n.textContent = t(n.dataset.t));
  document.getElementById("projectName").textContent = S.overview && S.overview.project ? S.overview.name : t("no_project");
}
async function loadBase() {
  [S.overview, S.guide, S.catalog] = await Promise.all([api("/api/overview"), S.guide || api("/api/guide"), S.catalog || api("/api/catalog")]);
  applyStatic(); renderNav();
}
async function refreshOverview(fresh) { S.overview = await api("/api/overview" + (fresh ? "?fresh=1" : "")); applyStatic(); renderNav(); }

function go(page, opts) {
  S.page = page;
  if (opts && opts.stage) S.stageSel = opts.stage;
  location.hash = page;
  window.scrollTo(0, 0);
  renderNav(); show();
}
async function show() {
  const v = document.getElementById("view");
  document.getElementById("pageTitle").textContent = t("p_" + S.page);
  document.getElementById("crumb").textContent = t("c_" + S.page);
  if (NEEDS_PROJECT.has(S.page) && !(S.overview && S.overview.project)) { v.replaceChildren(noProject()); return; }
  v.replaceChildren(el("div", {class: "empty"}, el("div", {class: "spin", style: "margin:0 auto 10px"}), t("checking")));
  const box = el("div"), ticket = ++S.ticket;  // a slow page must not overwrite the page the user moved to
  try { await VIEWS[S.page](box); if (ticket === S.ticket) v.replaceChildren(box); }
  catch (e) { if (ticket === S.ticket) v.replaceChildren(el("div", {class: "callout bad"}, String(e.message || e))); }
}
function noProject() {
  return el("div", {class: "card empty"}, el("h2", {}, t("no_project")), el("p", {}, t("no_project_d")),
    el("button", {class: "btn primary", on: () => go("projects")}, t("go_projects")));
}

// ------------------------------------------------------------------ jobs (drawer)
let drawerJob = null, drawerSince = 0, pollTimer = null;
async function startJob(actionId, values, opts) {
  const action = [...S.catalog.actions].find(a => a.id === actionId);
  if (action && action.careful && !(await confirmBox(L(action, "label"), t("confirm_careful")))) return null;
  try {
    const job = await api("/api/jobs/start", {action: actionId, values: values || {}});
    openDrawer(job, opts);
    return job;
  } catch (e) { toast(e.message, "bad"); return null; }
}
function openDrawer(job, opts) {
  drawerJob = job; drawerSince = 0; drawerJob.after = opts && opts.after;
  document.getElementById("drawer").hidden = false;
  document.getElementById("drawerTitle").textContent = job.label;
  document.getElementById("drawerSub").textContent = job.command;
  document.getElementById("drawerOut").textContent = "";
  poll();
}
async function poll() {
  clearTimeout(pollTimer);
  if (!drawerJob) return;
  try {
    const d = await api(`/api/job?id=${drawerJob.id}&since=${drawerSince}`);
    const out = document.getElementById("drawerOut");
    if (d.text.length) { out.textContent += d.text.join("\n") + "\n"; out.scrollTop = out.scrollHeight; }
    drawerSince = d.next_since != null ? d.next_since : drawerSince + d.text.length;
    const pill = document.getElementById("jobPill");
    document.getElementById("drawerStop").hidden = !d.running;
    if (d.running) {
      pill.hidden = false; pill.replaceChildren(el("span", {class: "spin"}), d.label);
      pollTimer = setTimeout(poll, 700);
    } else {
      pill.hidden = true;
      document.getElementById("drawerTitle").textContent = `${d.label} — ${d.code === 0 ? t("finished_ok") : t("finished_bad")} (${d.code})`;
      toast(`${d.label}: ${d.code === 0 ? t("finished_ok") : t("finished_bad")}`, d.code === 0 ? "ok" : "bad");
      const after = drawerJob.after;
      await refreshOverview(true);
      if (after) after(d); else if (["home", "checks", "journey", "approvals", "activity"].includes(S.page)) show();
    }
  } catch (e) { toast(e.message, "bad"); }
}
document.getElementById("drawerClose").addEventListener("click", () => { document.getElementById("drawer").hidden = true; });
document.getElementById("drawerStop").addEventListener("click", async () => { if (drawerJob) { await api("/api/jobs/stop", {id: drawerJob.id}); } });
document.getElementById("jobPill").addEventListener("click", () => { document.getElementById("drawer").hidden = false; });

async function secureWindow(actionId, values) {
  try {
    await api("/api/secure-window", {action: actionId, values});
    await modal(done => [el("h2", {}, icon("lock"), " ", t("open_window")), el("p", {}, t("window_opened")),
      el("div", {class: "row"}, el("button", {class: "btn primary", on: () => done(true)}, "OK"))]);
  } catch (e) { toast(e.message, "bad"); }
}

// ------------------------------------------------------------------ shared pieces
function groupItems(items) {
  const groups = {};
  for (const b of items) (groups[b.fix || (b.check ? b.check : t("fix_by_hand"))] ||= []).push(b);
  return Object.entries(groups).sort((a, b) => b[1].length - a[1].length);
}
function issueGroups(items, kind, limitGroups) {
  const out = [];
  const groups = groupItems(items);
  groups.slice(0, limitGroups || 999).forEach(([fix, list], i) => {
    const task = `Fix these problems found by the Q1 Research OS check (${fix}):\n` + list.map(x => "- " + x.text).join("\n") +
      "\nThen run the stage check again and report. Never approve and never edit ledgers by hand.";
    out.push(el("details", {class: "issue-group", open: i < 2 && kind !== "warn" ? true : null},
      el("summary", {}, el("span", {class: "sev " + (kind === "warn" ? "warn" : "")}), el("span", {class: "t"}, fix),
        el("span", {class: "chip " + (kind === "warn" ? "warn" : "bad")}, list.length)),
      el("ul", {}, list.slice(0, 30).map(x => el("li", {}, x.text)), list.length > 30 ? el("li", {class: "muted"}, `… +${list.length - 30}`) : null),
      kind !== "warn" ? el("div", {class: "foot"}, el("button", {class: "btn small", on: (e) => copyText(task, e.currentTarget)}, icon("copy"), t("copy_task"))) : null));
  });
  if (limitGroups && groups.length > limitGroups) out.push(el("p", {class: "muted small"}, `… +${groups.length - limitGroups}`));
  return out;
}
function reportView(report) {
  if (!report) return [el("div", {class: "callout ok"}, t("all_done"))];
  const out = [];
  if (report.ok) out.push(el("div", {class: "callout ok"}, t("pass_live")));
  if (report.blockers.length) out.push(el("div", {class: "eyebrow", style: "margin-top:12px"}, `${t("blockers")} (${report.blockers.length})`), ...issueGroups(report.blockers));
  if (report.warnings.length) out.push(el("div", {class: "eyebrow", style: "margin-top:18px"}, `${t("warnings")} (${report.warnings.length})`), ...issueGroups(report.warnings, "warn"));
  return out;
}
function stageClass(s) {
  const ov = S.overview;
  if (s.stale) return "stale";
  if (s.passed) return "ok";
  if (ov.blocked && ov.blocked.stage === s.id) return "blocked";
  if (s.id === ov.current) return "cur";
  return "";
}
function stepper() {
  const ov = S.overview;
  return el("div", {class: "stepper"}, ov.stages.map(s => el("button", {class: stageClass(s) + (s.id === ov.current ? " cur" : ""), title: stageTitle(s.id),
    on: () => go("journey", {stage: s.id})}, el("div", {class: "bar"}), el("span", {class: "lbl"}, `${s.position}. ${stageTitle(s.id)}`))));
}
function ring(done, total) {
  const r = 62, c = 2 * Math.PI * r, f = done / total;
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg"); svg.setAttribute("viewBox", "0 0 150 150");
  const mk = (stroke, dash) => { const ci = document.createElementNS(ns, "circle"); ci.setAttribute("cx", 75); ci.setAttribute("cy", 75); ci.setAttribute("r", r);
    ci.setAttribute("fill", "none"); ci.setAttribute("stroke", stroke); ci.setAttribute("stroke-width", 12); ci.setAttribute("stroke-linecap", "round");
    if (dash != null) ci.setAttribute("stroke-dasharray", `${dash} ${c}`); return ci; };
  svg.append(mk("var(--line)"), mk("var(--accent)", c * f));
  return el("div", {class: "ring"}, svg, el("div", {class: "num"}, el("div", {}, el("b", {}, `${done}/${total}`), el("span", {}, t("passed_n")))));
}
function whoCols(g) {
  return el("div", {class: "guide-box"},
    el("div", {class: "gb-head"}, icon("help"), el("b", {}, t("gb_title"))),
    el("div", {class: "who three"},
      el("div", {class: "col you"}, el("h3", {}, "👤 ", t("gb_now")), el("ul", {class: "ticks"}, (g.you || []).map(x => el("li", {}, x)))),
      el("div", {class: "col ai"}, el("h3", {}, "✦ ", t("gb_sys")), el("ul", {class: "ticks"}, (g.ai || []).map(x => el("li", {}, x)))),
      el("div", {class: "col judge"}, el("h3", {}, "⚖ ", t("gb_judge")), el("ul", {class: "ticks"}, (g.judge || []).map(x => el("li", {}, x))))));
}
function step0Card(agents) {
  const s0 = (S.guide.step0 && (S.guide.step0[lang] || S.guide.step0.en)) || {};
  const ready = agents.some(a => a.installed);
  return el("div", {class: "card step0" + (ready ? " ok" : "")},
    el("div", {class: "row"}, el("span", {class: "chip " + (ready ? "ok" : "you")}, ready ? "✓ " + t("installed") : "0"),
      el("h2", {style: "margin:0;flex:1"}, s0.title || ""),
      el("button", {class: "btn " + (ready ? "" : "primary"), on: () => go("assistant")}, icon("assistant"), t("step0_btn"))),
    el("p", {class: "muted", style: "margin:8px 0 12px"}, s0.plain || ""), whoCols(s0));
}
function checkpointBanner(cp, agents, reload) {
  if (!cp || cp.status === "finished") return null;
  const kind = {paused_quota: "warn", stopped_error: "bad", running: "info", open_in_window: "info"}[cp.status] || "info";
  const title = {paused_quota: t("cp_paused"), stopped_error: t("cp_stopped"), running: t("cp_running"), open_in_window: t("cp_window")}[cp.status] || cp.status;
  const usable = agents.filter(a => a.installed);
  const pick = el("select", {}, usable.filter(a => a.id !== cp.agent).map(a => el("option", {value: a.id}, a.name)));
  const resume = async (agent) => { try { const r = await api("/api/agents/resume", {agent});
    if (r.job) openDrawer(r.job); else toast(t("opened") + ": " + r.agent, "ok"); reload(); } catch (e) { toast(e.message, "bad"); } };
  const box = el("div", {class: "callout " + kind + " cp"},
    el("div", {class: "row"}, el("b", {style: "flex:1;font-size:15px"}, title),
      el("span", {class: "muted small"}, `${t("cp_stage")}: ${stageTitle(cp.stage)} · ${cp.agent_name} · ${t("cp_when")} ${ago(new Date(cp.updated * 1000).toISOString())}`)),
    cp.reason ? el("div", {class: "small", style: "margin-top:6px"}, el("b", {}, t("cp_reason") + ": "), el("code", {}, cp.reason)) : null);
  if (cp.status === "paused_quota" || cp.status === "stopped_error") {
    box.append(el("p", {class: "small", style: "margin:8px 0"}, t("cp_intro")),
      el("div", {class: "row"}, el("button", {class: "btn primary small", on: () => resume(cp.agent)}, icon("play"), t("cp_resume")),
        usable.length > 1 || (usable.length && usable[0].id !== cp.agent) ? [pick, el("button", {class: "btn small", on: () => resume(pick.value)}, t("cp_switch"))] : null,
        el("button", {class: "btn ghost small", on: async () => { await api("/api/agents/checkpoint/clear", {}); reload(); }}, t("cp_clear"))));
  }
  return box;
}
async function giveToAI(stage) { S.taskStage = stage; go("assistant"); }

// ------------------------------------------------------------------ pages
const VIEWS = {
  async home(v) {
    const ov = S.overview;
    const passed = ov.stages.filter(s => s.passed && !s.stale).length;
    if (ov.current === "DONE") {
      v.append(el("div", {class: "card hero done"}, el("div", {},
        el("span", {class: "chip ok"}, "✓ " + t("all_done_t")), el("h2", {}, t("all_done_t")), el("p", {class: "lead"}, t("all_done")),
        el("div", {class: "row"}, el("button", {class: "btn primary", on: () => openRel("submission/out", true)}, icon("open"), t("btn_open_sub")),
          el("button", {class: "btn", on: () => startJob("report")}, L((S.catalog && S.catalog.actions.find(a => a.id === "report")) || {label: "Final report", label_bn: "চূড়ান্ত রিপোর্ট"}, "label")))), ring(passed, ov.stages.length)), el("div", {class: "card"}, stepper()));
      return;
    }
    const g = G(ov.current);
    const youTurn = ov.next_who === "you";
    try {
      const ag = await api(`/api/agents?lang=${lang}`);
      const banner = checkpointBanner(ag.checkpoint, ag.agents, () => show());
      if (banner) v.append(banner);
      if (!ag.agents.some(a => a.installed) || ov.current === "intake") v.append(step0Card(ag.agents));
    } catch (e) { /* the brain card is optional on Home */ }
    const stepText = {fix: t("step_fix"), work: t("step_work"), approve_or_check: t("step_approve")}[ov.next_step];
    const actions = el("div", {class: "row"});
    if (ov.current === "human_review") {
      actions.append(
        el("button", {class: "btn", on: () => openRel("review/HUMAN_REVIEW_BRIEF.md")}, icon("doc"), t("hr_open_brief")),
        el("button", {class: "btn primary", on: () => startJob("human-review-analyse")}, icon("checks"), t("hr_analyse")),
        el("button", {class: "btn you", on: () => secureWindow("human-review-sign-off", {})}, icon("lock"), t("hr_signoff")));
    } else if (ov.current === "submission") {
      actions.append(
        el("button", {class: "btn primary", on: () => startJob("export-latex", {})}, icon("doc"), t("sub_latex")),
        el("button", {class: "btn", on: () => startJob("build-pack", {})}, icon("open"), t("sub_pack")),
        el("button", {class: "btn you", on: () => go("approvals")}, icon("lock"), t("btn_approve_go")));
    } else if (ov.next_step === "approve_or_check") {
      actions.append(el("button", {class: "btn primary", on: () => checkStage()}, icon("checks"), t("btn_check_stage")),
        el("button", {class: "btn you", on: () => go("approvals")}, icon("lock"), t("btn_approve_go")));
    } else {
      actions.append(el("button", {class: "btn primary", on: () => giveToAI(ov.current)}, icon("assistant"), t("btn_give_ai")),
        el("button", {class: "btn", on: () => checkStage()}, icon("checks"), t("btn_check_stage")));
      if (ov.items.length) actions.append(el("button", {class: "btn ghost", on: () => go("checks")}, `${t("btn_see_problems")} (${ov.blocked_count})`));
    }
    v.append(el("div", {class: "card hero" + (youTurn ? " you" : "")},
      el("div", {},
        el("div", {class: "row"}, el("span", {class: "eyebrow"}, t("next_step")), el("span", {class: "chip accent"}, t("stage_of", {n: ov.stages.find(s => s.id === ov.current).position + 1, total: ov.stages.length})),
          el("span", {class: "chip " + (youTurn ? "you" : "ai")}, youTurn ? "👤 " + t("who_you") : "✦ " + t("who_ai"))),
        el("h2", {}, g.title || ov.current), el("p", {class: "lead"}, g.plain || ""),
        el("div", {class: "callout " + (ov.next_step === "fix" ? "warn" : "info")}, stepText), el("div", {style: "height:14px"}), actions),
      ring(passed, ov.stages.length)));
    v.append(el("div", {class: "card"}, stepper()));
    v.append(el("div", {class: "card"}, whoCols(g),
      el("div", {class: "grid2", style: "margin-top:14px"},
        el("div", {class: "callout ok"}, el("b", {}, t("done_when") + ": "), g.done || ""),
        el("div", {class: "callout warn"}, el("b", {}, t("if_skip") + ": "), g.skip || ""))));
    const last = el("div", {class: "card"}, el("div", {class: "row"}, el("h2", {style: "margin:0;flex:1"}, t("last_check")),
      ov.blocked_at ? el("span", {class: "muted small"}, ago(ov.blocked_at)) : null));
    if (ov.items.length) {
      last.append(el("p", {class: "muted"}, t("problems_n", {n: ov.blocked_count})), ...issueGroups(ov.items, null, 3),
        el("div", {class: "row", style: "margin-top:12px"}, el("button", {class: "btn small", on: () => go("checks")}, t("btn_see_problems"))));
    } else last.append(el("p", {class: "muted"}, ov.passed_at[ov.current] ? t("no_problems") : t("never_checked")));
    const nextIdx = ov.stages.findIndex(s => s.id === ov.current) + 1;
    const after = nextIdx < ov.stages.length ? ov.stages[nextIdx] : null;
    v.append(el("div", {class: "grid2"}, last, after ? el("div", {class: "card"}, el("h2", {}, t("after_this")),
      el("div", {class: "row"}, el("span", {class: "chip"}, t("stage_of", {n: after.position + 1, total: ov.stages.length})), after.needs_approval ? el("span", {class: "chip you"}, "🔒 " + t("p_approvals")) : null),
      el("h3", {style: "margin-top:10px"}, stageTitle(after.id)), el("p", {class: "muted"}, G(after.id).plain || "")) : null));
  },

  async journey(v) {
    const ov = S.overview;
    const sel = S.stageSel || (ov.current === "DONE" ? "revision" : ov.current);
    const list = el("div", {class: "card stage-list"}, ov.stages.map(s => el("button", {class: "stage-item " + stageClass(s) + (s.id === sel ? " on" : "") + (s.id === ov.current ? " cur" : ""),
      on: () => { S.stageSel = s.id; show(); }}, el("span", {class: "n"}, s.passed && !s.stale ? "✓" : s.position),
      el("span", {class: "nm"}, stageTitle(s.id), el("small", {}, s.stale ? t("stale") : s.passed ? "✓ " + ago(ov.passed_at[s.id]) : s.id === ov.current ? t("current") : "")),
      s.needs_approval ? el("span", {title: t("p_approvals")}, s.approved ? "✓🔒" : "🔒") : null)));
    const d = await api(`/api/stage?id=${sel}`);
    const g = G(sel);
    const detail = el("div", {});
    detail.append(el("div", {class: "card"},
      el("div", {class: "row"}, el("span", {class: "chip accent"}, t("stage_of", {n: ov.stages.find(s => s.id === sel).position + 1, total: ov.stages.length})),
        d.passed ? el("span", {class: "chip ok"}, "✓ PASS") : null, d.needs_approval ? el("span", {class: "chip " + (d.approved ? "ok" : "you")}, "🔒 " + (d.approved ? t("approved") : t("needs_you"))) : null),
      el("h2", {style: "font-size:22px;margin:10px 0 4px"}, g.title || d.name), el("p", {class: "lead", style: "margin:0 0 14px;color:var(--ink-2)"}, g.plain || ""),
      whoCols(g),
      el("div", {class: "grid2", style: "margin-top:14px"}, el("div", {class: "callout ok"}, el("b", {}, t("done_when") + ": "), g.done || ""),
        el("div", {class: "callout warn"}, el("b", {}, t("if_skip") + ": "), g.skip || ""))));
    const acts = el("div", {class: "row"},
      el("button", {class: "btn primary", on: () => giveToAI(sel)}, icon("assistant"), t("ask_ai_stage")),
      el("button", {class: "btn", on: () => startJob("gate", {stage: sel})}, icon("checks"), t("btn_check_stage")),
      d.needs_approval ? el("button", {class: "btn you", on: () => secureWindow("approve", {stage: sel})}, icon("lock"), t("approve_stage")) : null);
    detail.append(el("div", {class: "card"}, el("h2", {}, t("stage_actions")), acts));
    if (d.items.length) detail.append(el("div", {class: "card"}, el("h2", {}, t("problems_n", {n: d.items.length})), ...issueGroups(d.items, null, 4)));
    detail.append(el("div", {class: "card"}, el("h2", {}, t("key_files")), el("ul", {class: "clean files"}, d.files.map(f => el("li", {},
      el("span", {class: "fdot " + (f.exists ? "ok" : "")}), el("span", {class: "path"}, f.pattern),
      el("span", {class: "muted small"}, f.exists ? (f.pattern.includes("*") ? t("items_n", {n: f.count}) : t("found")) : t("missing")),
      f.exists ? el("button", {class: "btn small", on: () => openRel(f.first, f.pattern.includes("*"))}, t(f.pattern.includes("*") ? "show_folder" : "open")) : null)))));
    const pb = el("div", {class: "doc", hidden: true});
    const pbBtn = el("button", {class: "btn small"}, t("view"));
    pbBtn.addEventListener("click", async () => {
      if (pb.hidden) { const r = await api(`/api/doc?playbook=${encodeURIComponent(d.playbook.split("/").pop())}`); pb.textContent = r.text; pb.hidden = false; pbBtn.textContent = t("hide"); }
      else { pb.hidden = true; pbBtn.textContent = t("view"); }
    });
    detail.append(el("div", {class: "card"}, el("div", {class: "row"}, el("h2", {style: "margin:0;flex:1"}, t("playbook")), pbBtn), el("div", {style: "height:10px"}), pb));
    v.append(el("div", {class: "journey"}, list, detail));
  },

  async assistant(v) {
    const d = await api(`/api/agents?lang=${lang}`);
    const ov = S.overview;
    const banner = checkpointBanner(d.checkpoint, d.agents, () => show());
    if (banner) v.append(banner);
    v.append(step0Card(d.agents));
    v.append(el("div", {class: "card"}, el("h2", {}, t("a_how")), el("div", {class: "steps"},
      el("div", {}, el("b", {}, t("a_s1")), el("span", {class: "muted small"}, t("a_s1d"))),
      el("div", {}, el("b", {}, t("a_s2")), el("span", {class: "muted small"}, t("a_s2d"))),
      el("div", {}, el("b", {}, t("a_s3")), el("span", {class: "muted small"}, t("a_s3d")))),
      el("div", {class: "compare", style: "margin-top:14px"},
        el("div", {class: "old"}, el("b", {}, t("old_way")), el("div", {}, t("old_way_d"))),
        el("div", {class: "new"}, el("b", {}, t("new_way")), el("div", {}, t("new_way_d"))))));
    const colors = {antigravity: "linear-gradient(135deg,#4285f4,#34a853)", claude: "linear-gradient(135deg,#d97757,#b85a3c)",
      opencode: "linear-gradient(135deg,#0f766e,#22c55e)", codex: "linear-gradient(135deg,#111,#555)"};
    if (!S.agentSel || !d.agents.find(a => a.id === S.agentSel && a.installed)) S.agentSel = (d.agents.find(a => a.installed) || d.agents[0]).id;
    const taskArea = el("textarea", {rows: 16});
    const stageSel = el("select", {}, ov.stages.map(s => el("option", {value: s.id}, `${s.position}. ${stageTitle(s.id)}`)));
    stageSel.value = S.taskStage || (ov.current === "DONE" ? "revision" : ov.current);
    const extra = el("input", {type: "text", placeholder: t("extra")});
    const rebuild = async () => { const r = await api("/api/agents/task", {stage: stageSel.value, extra: extra.value}); taskArea.value = r.prompt; };
    stageSel.addEventListener("change", rebuild);
    const cards = el("div", {class: "agents"});
    const drawCards = () => cards.replaceChildren(...d.agents.map(a => {
      const files = Object.entries(a.rule_files);
      return el("div", {class: "card agent" + (a.id === S.agentSel ? " sel" : ""), on: () => { S.agentSel = a.id; localStorage.setItem("ros_agent", a.id); drawCards(); }},
        el("div", {class: "head"}, el("div", {class: "av", style: `background:${colors[a.id]}`}, a.name[0]),
          el("div", {}, el("div", {class: "nm"}, a.name), el("div", {class: "mk"}, a.maker))),
        el("div", {class: "row chips"}, el("span", {class: "chip " + (a.installed ? "ok" : "")}, a.installed ? "✓ " + t("installed") : t("not_installed")),
          a.installed ? el("span", {class: "chip " + (a.auth && a.auth.signed_in ? "ok" : "warn"), title: (a.auth && a.auth.hint) || ""},
            a.auth && a.auth.signed_in ? "✓ " + t("signed_in") : t("sign_in_unknown")) : null),
        a.installed && !(a.auth && a.auth.signed_in) && a.auth ? el("div", {class: "small muted"}, a.auth.hint) : null,
        el("div", {class: "small muted"}, L(a, "how")),
        el("div", {class: "small"}, t("reads") + ": ", files.map(([f, ok], i) => [i ? ", " : "", el("span", {class: ok ? "" : "muted", title: ok ? t("rules_ok") : t("rules_missing")}, (ok ? "✓ " : "✗ ") + f)]),
          " · ", el("span", {class: a.skills_installed ? "" : "muted"}, a.skills_installed ? "✓ " + t("skills_ok") : "✗ " + t("skills_missing"))),
        el("div", {class: "row"},
          a.installed ? el("button", {class: "btn primary small", on: async (e) => { e.stopPropagation(); try {
            const r = await api("/api/agents/open", {agent: a.id, prompt: taskArea.value, stage: stageSel.value}); toast(r.copied ? t("ide_copied") : t("opened"), "ok"); } catch (err) { toast(err.message, "bad"); } }},
            icon("open"), t("open_project")) : el("a", {class: "btn small", href: a.url, target: "_blank", rel: "noopener noreferrer"}, t("get_it")),
          a.can_background ? el("button", {class: "btn small", title: t("bg_note"), on: async (e) => { e.stopPropagation(); try {
            const job = await api("/api/agents/run", {agent: a.id, prompt: taskArea.value, stage: stageSel.value}); openDrawer(job); } catch (err) { toast(err.message, "bad"); } }},
            icon("play"), t("run_bg")) : null));
    }));
    drawCards();
    v.append(el("div", {class: "section"}, el("span", {class: "eyebrow"}, t("a_s1") + " · " + t("a_s2")), cards));
    v.append(el("div", {class: "card", style: "margin-top:16px"}, el("div", {class: "row"}, el("h2", {style: "margin:0;flex:1"}, t("task")),
      el("label", {class: "small muted"}, t("for_stage") + " "), stageSel),
      el("p", {class: "muted small"}, t("task_hint")), taskArea,
      el("div", {class: "row", style: "margin-top:10px"}, el("div", {style: "flex:1;min-width:240px"}, extra),
        el("button", {class: "btn", on: rebuild}, t("rebuild")),
        el("button", {class: "btn primary", on: (e) => copyText(taskArea.value, e.currentTarget)}, icon("copy"), t("copy"))),
      el("p", {class: "muted small", style: "margin-bottom:0"}, t("bg_note"))));
    if (S.taskStage && S.taskStage !== ov.current) await rebuild(); else taskArea.value = d.prompt;
    S.taskStage = null;
  },

  async checks(v) {
    const ov = S.overview;
    v.append(el("div", {class: "card"}, el("div", {class: "row"},
      el("div", {style: "flex:1"}, el("h2", {style: "margin:0"}, `${t("checks_saved")}: ${stageTitle(ov.current)}`),
        el("div", {class: "muted small"}, ov.blocked_at ? ago(ov.blocked_at) : t("never_checked"))),
      el("button", {class: "btn primary", on: () => checkStage()}, icon("checks"), t("run_full")),
      el("button", {class: "btn", on: async () => { const box = document.getElementById("liveBox"); box.replaceChildren(el("div", {class: "empty"}, el("div", {class: "spin", style: "margin:0 auto 10px"}), t("checking")));
        try { const r = await api("/api/next"); box.replaceChildren(...reportView(r.report)); } catch (e) { box.replaceChildren(el("div", {class: "callout bad"}, e.message)); } }}, t("run_live"))),
      el("div", {id: "liveBox"}, ov.items.length ? issueGroups(ov.items) : el("p", {class: "muted"}, ov.blocked_at ? t("no_problems") : t("never_checked")))));
    const readerBox = el("div");
    v.append(el("div", {class: "card"}, el("div", {class: "row"}, el("div", {style: "flex:1"}, el("h2", {style: "margin:0"}, t("reader")), el("div", {class: "muted small"}, t("reader_d"))),
      el("button", {class: "btn", on: async () => { readerBox.replaceChildren(el("div", {class: "spin"})); try { readerBox.replaceChildren(...reportView(await api("/api/reader"))); } catch (e) { readerBox.replaceChildren(el("div", {class: "callout bad"}, e.message)); } }}, icon("play"), t("run"))), readerBox));
    const checkAction = S.catalog.actions.find(a => a.id === "check");
    const sel = el("select", {}, checkAction.fields[0].choices.map(c => el("option", {value: c}, c)));
    v.append(el("div", {class: "card"}, el("h2", {}, t("one_verifier")), el("p", {class: "muted small"}, L(checkAction, "help")),
      el("div", {class: "row"}, sel, el("button", {class: "btn", on: () => startJob("check", {what: sel.value})}, icon("play"), t("run")))));
  },

  async approvals(v) {
    const d = await api("/api/approvals");
    v.append(el("div", {class: "callout info"}, icon("lock"), " ", t("ap_intro")));
    for (const a of d.approvals) {
      const state = a.approved ? ["ok", "✓ " + t("approved")] : a.stale ? ["warn", t("stale")] : (a.passed || a.current) ? ["you", t("needs_you")] : ["", t("not_yet")];
      const title = a.stage === "proposal" ? (lang === "bn" ? "প্রস্তাব" : "Proposal") : stageTitle(a.stage);
      const card = el("div", {class: "card"}, el("div", {class: "row"}, el("h2", {style: "margin:0;flex:1"}, title), el("span", {class: "chip " + state[0]}, state[1]),
        a.approved_at ? el("span", {class: "muted small"}, ago(a.approved_at)) : null));
      if (a.stage === "proposal") card.append(el("p", {class: "muted small"}, t("proposal_note")));
      if (a.checklist.length) card.append(el("div", {class: "eyebrow", style: "margin-top:10px"}, t("checklist")), el("ul", {class: "ticks small"}, a.checklist.map(c => el("li", {title: c.id}, c.text))));
      const row = el("div", {class: "row", style: "margin-top:12px"});
      if (a.packet) {
        const docBox = el("div", {class: "doc", hidden: true});
        if (a.packet_exists) row.append(el("button", {class: "btn small", on: async () => { if (docBox.hidden) { docBox.textContent = (await api(`/api/doc?rel=${encodeURIComponent(a.packet)}`)).text; } docBox.hidden = !docBox.hidden; }}, icon("doc"), t("packet")));
        row.append(el("button", {class: "btn small", on: () => startJob("packet", {stage: a.stage}, {after: () => show()})}, t("make_packet")));
        card.append(row, docBox);
      } else card.append(row);
      if (!a.approved) row.append(el("button", {class: "btn you small", on: () => secureWindow("approve", {stage: a.stage})}, icon("lock"), t("approve_secure")));
      v.append(card);
    }
    v.append(el("div", {class: "section"}, el("span", {class: "eyebrow"}, t("other_decisions")),
      el("div", {class: "tools"}, S.catalog.human.filter(h => h.id !== "approve").map(h => actionCard(h, true)))));
  },

  async tools(v) {
    const groups = ["everyday", "proposal", "literature", "data", "analysis", "writing", "records", "setup"];
    const gi = {everyday: "everyday", proposal: "doc", literature: "search", data: "data", analysis: "chart", writing: "doc", records: "record", setup: "gear"};
    const wrap = el("div", {class: "tool-groups"});
    for (const g of groups) {
      const acts = S.catalog.actions.filter(a => a.group === g);
      if (!acts.length) continue;
      wrap.append(el("div", {}, el("div", {class: "eyebrow", style: "margin-bottom:10px"}, t("t_" + g)), el("div", {class: "tools"}, acts.map(a => actionCard(a, false, gi[g])))));
    }
    v.append(wrap);
  },

  async activity(v) {
    const [j, r] = await Promise.all([api("/api/jobs"), api("/api/runs")]);
    v.append(el("div", {class: "card"}, el("h2", {}, t("jobs")), j.jobs.length ? el("ul", {class: "clean jobs"}, j.jobs.map(x => el("li", {on: () => openDrawer(x)},
      x.running ? el("span", {class: "spin"}) : el("span", {class: "chip " + (x.code === 0 ? "ok" : "bad")}, x.code === 0 ? "✓" : x.code),
      el("div", {class: "jl"}, el("b", {}, x.label), el("code", {}, x.command)), el("span", {class: "muted small"}, ago(new Date(x.started * 1000).toISOString()))))) : el("p", {class: "muted"}, t("no_jobs"))));
    const when = iso => { const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleString(lang === "bn" ? "bn-BD" : "en-GB", {dateStyle: "medium", timeStyle: "short"}); };
    v.append(el("div", {class: "card"}, el("h2", {}, t("runs")), r.runs.length ? el("div", {style: "overflow:auto;max-height:560px"}, el("table", {class: "runs"},
      el("tr", {}, el("th", {style: "width:170px"}, t("col_when")), el("th", {}, t("col_cmd")), el("th", {style: "width:90px"}, t("col_result")), el("th", {style: "width:90px"}, t("col_secs"))),
      r.runs.map(row => el("tr", {}, el("td", {style: "white-space:nowrap"}, when(row.timestamp_utc)), el("td", {class: "mono"}, row.command || "", row.notes ? el("div", {class: "muted small"}, row.notes) : null),
        el("td", {}, el("span", {class: "chip " + (row.exit_code === "0" ? "ok" : "bad")}, row.exit_code === "0" ? "✓ 0" : row.exit_code)),
        el("td", {}, row.duration_s || ""))))) : el("p", {class: "muted"}, t("no_runs"))));
  },

  async projects(v) {
    const d = await api("/api/projects");
    v.append(el("div", {class: "card"}, el("h2", {}, t("recent")), d.projects.length ? el("div", {class: "projects"}, d.projects.map(p => el("div", {class: "card proj" + (p.current ? " cur" : ""),
      on: async () => { if (!p.exists) return; await api("/api/projects/open", {path: p.path}); S.stageSel = null; await refreshOverview(true); go("home"); }},
      el("div", {class: "row"}, el("b", {style: "flex:1"}, p.name), p.current ? el("span", {class: "chip accent"}, t("current")) : null, !p.exists ? el("span", {class: "chip bad"}, t("missing")) : null),
      el("div", {class: "p"}, p.path), p.exists ? el("div", {class: "small muted"}, t("stage_now", {s: p.stage === "DONE" ? "✓" : stageTitle(p.stage)}), ` · ${p.passed}/${(S.catalog && S.catalog.stages.length) || 13}`) : null,
      el("div", {}, el("button", {class: "btn small ghost", on: async (e) => { e.stopPropagation(); await api("/api/projects/forget", {path: p.path}); show(); }}, t("forget")))))) : el("p", {class: "muted"}, t("no_recent"))));
    // open existing
    const openPath = el("input", {type: "text", placeholder: d.home + "/research/my-project"});
    v.append(el("div", {class: "card"}, el("h2", {}, t("open_existing")), el("div", {class: "field"}, el("label", {}, t("path")),
      el("div", {class: "pick"}, openPath, el("button", {class: "btn", on: async () => { const r = await api("/api/pick", {kind: "folder"}); if (r.path) openPath.value = r.path; }}, t("browse")),
        el("button", {class: "btn primary", on: async () => { try { await api("/api/projects/open", {path: openPath.value}); await refreshOverview(true); go("home"); } catch (e) { toast(e.message, "bad"); } }}, t("open_btn"))))));
    // create new
    const name = el("input", {type: "text", placeholder: "my-first-study"});
    const parent = el("input", {type: "text", value: d.home + "/research"});
    const domain = el("select", {}, d.domains.map(x => el("option", {value: x}, x === "_template" ? "general (no domain pack)" : x)));
    const trackA = el("input", {type: "radio", name: "track", value: "A", checked: true}), trackB = el("input", {type: "radio", name: "track", value: "B"});
    v.append(el("div", {class: "card"}, el("h2", {}, t("new_project")),
      el("div", {class: "grid2"}, el("div", {class: "field"}, el("label", {}, t("name")), name),
        el("div", {class: "field"}, el("label", {}, t("location")), el("div", {class: "pick"}, parent,
          el("button", {class: "btn", on: async () => { const r = await api("/api/pick", {kind: "folder"}); if (r.path) parent.value = r.path; }}, t("browse"))))),
      el("div", {class: "field"}, el("label", {}, t("track_t")), el("div", {class: "choice"},
        el("label", {}, trackA, el("b", {}, t("track_a")), el("span", {class: "small muted"}, t("track_a_d"))),
        el("label", {}, trackB, el("b", {}, t("track_b")), el("span", {class: "small muted"}, t("track_b_d"))))),
      el("div", {class: "field"}, el("label", {}, t("domain")), domain),
      el("button", {class: "btn primary", on: async (e) => { e.currentTarget.disabled = true; try {
        await api("/api/projects/create", {parent: parent.value, name: name.value, track: trackB.checked ? "B" : "A", domain: domain.value});
        toast("✓ " + name.value, "ok"); await refreshOverview(true); go("home"); } catch (err) { toast(err.message, "bad"); e.currentTarget.disabled = false; } }}, t("create"))));
  },

  async settings(v) {
    const [s, tools] = await Promise.all([api("/api/settings"), api("/api/tools")]);
    const langSel = el("select", {}, el("option", {value: "en"}, "English"), el("option", {value: "bn"}, "বাংলা"));
    langSel.value = lang; langSel.addEventListener("change", () => setLang(langSel.value));
    v.append(el("div", {class: "grid2"},
      el("div", {class: "card"}, el("h2", {}, t("s_lang")), el("p", {class: "muted small"}, t("s_lang_d")), langSel),
      el("div", {class: "card"}, el("h2", {}, t("s_hermes")), el("p", {class: "muted small"}, t("s_hermes_d")),
        el("div", {class: "row"}, el("span", {class: "chip " + (s.hermes ? "ok" : "")}, s.hermes ? "● " + t("on") : "○ " + t("off")),
          el("button", {class: "btn small", on: async () => { await api("/api/hermes/switch", {on: !s.hermes}); show(); }}, s.hermes ? t("turn_off") : t("turn_on"))))));
    const keys = el("div", {class: "card"}, el("h2", {}, t("s_keys")), el("p", {class: "muted small"}, t("s_keys_d")));
    for (const k of s.keys) {
      const input = el("input", {type: k.secret ? "password" : "text", placeholder: k.set ? k.shown : "", autocomplete: "off"});
      keys.append(el("div", {class: "field"}, el("label", {}, k.key, k.set ? el("span", {class: "chip ok", style: "margin-left:8px"}, "✓") : null),
        el("div", {class: "pick"}, input, el("button", {class: "btn", on: async () => { try { await api("/api/settings", {key: k.key, value: input.value}); toast(t("saved"), "ok"); show(); } catch (e) { toast(e.message, "bad"); } }}, t("save"))),
        el("span", {class: "hint"}, k.what, k.from_env ? ` (env ${k.env})` : "")));
    }
    v.append(keys);
    v.append(el("div", {class: "card"}, el("h2", {}, t("s_tools")), el("table", {}, el("tr", {}, el("th", {}, "tool"), el("th", {}, "status"), el("th", {}, "purpose")),
      tools.tools.map(x => el("tr", {}, el("td", {class: "mono"}, x.id), el("td", {}, el("span", {class: "chip " + (x.service ? "" : x.found ? "ok" : "warn")}, x.service ? t("tool_service") : x.found ? t("tool_ok") : t("tool_missing"))),
        el("td", {class: "small"}, x.purpose)))), el("div", {class: "row", style: "margin-top:12px"},
        el("button", {class: "btn small", on: () => startJob("setup-plan")}, S.catalog.actions.find(a => a.id === "setup-plan") && L(S.catalog.actions.find(a => a.id === "setup-plan"), "label")),
        el("button", {class: "btn small", on: () => startJob("setup-install")}, L(S.catalog.actions.find(a => a.id === "setup-install"), "label")))));
    v.append(el("div", {class: "grid2"},
      el("div", {class: "card"}, el("h2", {}, t("s_shortcut")), el("p", {class: "muted small"}, t("s_shortcut_d")),
        el("button", {class: "btn", on: async () => { const r = await api("/api/shortcut", {}); toast("✓ " + r.path, "ok"); }}, t("make_shortcut"))),
      el("div", {class: "card"}, el("h2", {}, t("s_about")), el("div", {class: "small"}, `rosctl ${s.version} · Python ${s.python} · ${s.platform}`),
        el("div", {class: "small muted mono", style: "margin-top:6px"}, s.framework))));
  },

  async help(v) {
    v.append(el("div", {class: "card"}, el("h2", {}, t("h_start")), el("div", {class: "steps", style: "grid-template-columns:1fr"},
      ["h1", "h2", "h3", "h4", "h5"].map(k => el("div", {}, t(k))))));
    const gl = S.guide.glossary[lang] || S.guide.glossary.en, fq = S.guide.faq[lang] || S.guide.faq.en;
    v.append(el("div", {class: "grid2"},
      el("div", {class: "card"}, el("h2", {}, t("h_faq")), el("div", {class: "faq"}, fq.map(([q, a]) => el("details", {}, el("summary", {}, q), el("p", {}, a))))),
      el("div", {class: "card"}, el("h2", {}, t("h_words")), el("dl", {class: "glossary"}, gl.map(([w, d]) => [el("dt", {}, w), el("dd", {}, d)])))));
    v.append(el("div", {class: "card"}, el("h2", {}, t("h_safety")), el("ul", {class: "ticks"}, ["safety1", "safety2", "safety3", "safety4"].map(k => el("li", {}, t(k))))));
  },

  async report(v) {
    const d = await api("/api/hermes/preview", {});
    v.append(el("div", {class: "callout info"}, t("r_intro")));
    if (!d.enabled) v.append(el("div", {class: "callout warn", style: "margin-top:12px"}, t("r_off"), " ", el("button", {class: "btn small", on: () => go("settings")}, t("p_settings"))));
    const blocked = el("div", {class: "card", style: "margin-top:16px"}, el("h2", {}, t("r_blocked")));
    if (!d.bundles.length) blocked.append(el("p", {class: "muted"}, t("r_none")));
    d.bundles.forEach((b, i) => {
      const msg = el("span", {class: "muted small"});
      const btn = el("button", {class: "btn primary small", disabled: !d.enabled || null, on: async () => { btn.disabled = true; try { const r = await api("/api/hermes/save", {id: b.id}); msg.textContent = "✓ " + r.saved; } catch (e) { btn.disabled = false; msg.textContent = e.message; } }}, t("save"));
      blocked.append(el("pre", {class: "doc"}, d.bytes[i]), el("div", {class: "row", style: "margin-top:8px"}, btn, msg));
    });
    v.append(blocked);
    const m = el("textarea", {rows: 5, style: "font-family:var(--font);font-size:14px"}), c = el("input", {type: "text"});
    const out = el("div");
    v.append(el("div", {class: "card"}, el("h2", {}, t("r_own")), el("div", {class: "field"}, el("label", {}, t("r_msg")), m),
      el("div", {class: "field"}, el("label", {}, t("r_cmd")), c),
      el("button", {class: "btn", on: async () => {
        const r = await api("/api/hermes/describe", {message: m.value, command: c.value});
        const note = el("span", {class: "muted small"});
        const save = el("button", {class: "btn primary small", disabled: !d.enabled || null, on: async () => { save.disabled = true; try { const s = await api("/api/hermes/describe", {message: m.value, command: c.value, id: r.bundle.id, save: true}); note.textContent = "✓ " + s.saved; } catch (e) { save.disabled = false; note.textContent = e.message; } }}, t("save"));
        out.replaceChildren(el("pre", {class: "doc", style: "margin-top:12px"}, r.bytes), el("div", {class: "row", style: "margin-top:8px"}, save, note));
      }}, t("preview")), out));
    try {
      const hl = await api("/api/hermes/learning");
      const gIn = el("input", {type: "text", placeholder: t("hl_guidance")});
      const pIn = el("input", {type: "text", placeholder: t("hl_pattern")});
      const learnCard = el("div", {class: "card", style: "margin-top:16px"},
        el("h2", {}, t("hl_title")),
        el("p", {class: "muted small"}, t("hl_desc")),
        hl.pinned ? el("div", {class: "chip ok", style: "margin-bottom:10px"}, "✓ " + t("hl_pinned") + ` (v${hl.pinned_version})`) : null,
        el("div", {class: "field"}, el("label", {}, t("hl_guidance")), gIn),
        el("div", {class: "field"}, el("label", {}, t("hl_pattern")), pIn),
        el("div", {class: "row"},
          el("button", {class: "btn primary small", on: async () => {
            try { await api("/api/hermes/learn", {guidance: gIn.value, pattern: pIn.value, stage: (S.overview && S.overview.current) || "*"}); toast(t("saved"), "ok"); show(); }
            catch (e) { toast(e.message, "bad"); }
          }}, t("hl_record")),
          el("button", {class: "btn small", on: async () => { try { await api("/api/hermes/propose", {min_repeats: 2}); show(); } catch (e) { toast(e.message, "bad"); } }}, t("hl_propose")),
          S.overview && S.overview.project ? el("button", {class: "btn you small", on: () => secureWindow("hermes-pin-rules", {})}, icon("lock"), t("hl_pin")) : null),
        el("h3", {style: "margin-top:16px"}, t("hl_proposals")),
        hl.proposals.length ? el("div", {}, hl.proposals.map(p => el("div", {class: "callout " + (p.status === "accepted" ? "ok" : "info"), style: "margin-top:8px"},
          el("div", {}, el("b", {}, `${p.id} v${p.version} [${p.status}] `), `(${p.kind}/${p.category}, ×${p.repeat_count}) — ${p.guidance}`),
          el("div", {class: "row", style: "margin-top:6px"},
            p.status === "pending" ? el("button", {class: "btn you small", on: () => secureWindow("hermes-accept-rule", {rule_id: p.id})}, icon("lock"), t("hl_accept")) : null,
            p.status === "pending" ? el("button", {class: "btn ghost small", on: () => secureWindow("hermes-reject-rule", {rule_id: p.id})}, icon("lock"), t("hl_reject")) : null,
            p.status === "accepted" ? el("button", {class: "btn you small", on: () => secureWindow("hermes-rollback-rule", {rule_id: p.id})}, icon("lock"), t("hl_rollback")) : null))))
          : el("p", {class: "muted small"}, t("hl_none")));
      v.append(learnCard);
    } catch (e) { /* learning panel optional if offline */ }
  }
};

// ------------------------------------------------------------------ action forms (Tools, Approvals)
function actionCard(a, human, ic) {
  const inputs = {};
  const body = el("div", {class: "body"});
  for (const f of a.fields) {
    let input;
    if (f.type === "check") {
      input = el("input", {type: "checkbox"});
      body.append(el("label", {class: "check"}, input, L(f, "label")));
    } else {
      if (f.type === "select" || f.type === "stage") {
        const choices = f.type === "stage" ? S.catalog.stages : f.choices;
        input = el("select", {}, f.required ? null : el("option", {value: ""}, "—"), choices.map(c => el("option", {value: c}, f.type === "stage" ? stageTitle(c) : c)));
        input.style.width = "100%";
      } else if (f.type === "longtext") input = el("textarea", {rows: 3, style: "font-family:var(--font);font-size:14px"});
      else input = el("input", {type: "text"});
      const pick = (f.type === "file" || f.type === "folder") ? el("button", {class: "btn small", on: async () => { const r = await api("/api/pick", {kind: f.type}); if (r.path) input.value = r.path; }}, t("browse")) : null;
      body.append(el("div", {class: "field"}, el("label", {}, L(f, "label"), f.required ? " *" : ""), pick ? el("div", {class: "pick"}, input, pick) : input,
        f.help ? el("span", {class: "hint"}, L(f, "help")) : null));
    }
    inputs[f.name] = input;
  }
  const values = () => Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.type === "checkbox" ? i.checked : i.value]));
  body.append(el("div", {class: "row"}, human
    ? el("button", {class: "btn you", on: () => secureWindow(a.id, values())}, icon("lock"), t("open_window"))
    : el("button", {class: "btn primary", on: () => startJob(a.id, values())}, icon("play"), t("run"))));
  return el("details", {class: "card tool"}, el("summary", {}, el("span", {class: "ic"}, icon(human ? "lock" : (ic || "play"))),
    el("div", {}, el("div", {class: "tt"}, L(a, "label"), a.network ? el("span", {class: "tag-net"}, "🌐 " + t("network")) : null, a.careful ? el("span", {class: "tag-net"}, "⚠ " + t("careful")) : null),
      el("div", {class: "ds"}, L(a, "help")))), body);
}
async function openRel(rel, reveal) { try { await api("/api/open", {rel, reveal: !!reveal}); } catch (e) { toast(e.message, "bad"); } }
function checkStage() { toast(t("check_started")); return startJob("gate", {}); }

// ------------------------------------------------------------------ boot
function setLang(l) { lang = l; localStorage.setItem("ros_lang", l); document.getElementById("lang").value = l; applyStatic(); renderNav(); show(); }
document.addEventListener("keydown", e => {
  if (e.key === "Escape") {
    const dr = document.getElementById("drawer");
    if (dr && !dr.hidden) dr.hidden = true;
  }
});
document.getElementById("lang").value = lang;
document.getElementById("lang").addEventListener("change", e => setLang(e.target.value));
document.getElementById("refresh").addEventListener("click", async () => { await refreshOverview(true); show(); });
document.getElementById("projectSwitch").addEventListener("click", () => go("projects"));
window.addEventListener("hashchange", () => {
  const p = location.hash.slice(1);
  if (!VIEWS[p] || p === S.page) return;
  S.page = p;
  window.scrollTo(0, 0);
  if (S.ready) { renderNav(); show(); }
});
(async () => {
  document.getElementById("view").replaceChildren(el("div", {class: "empty"}, el("div", {class: "spin", style: "margin:0 auto 10px"}), t("loading_project")));
  try {
    await loadBase();
    S.ready = true;
    const p = location.hash.slice(1);
    S.page = VIEWS[p] ? p : (S.overview.project ? "home" : "projects");
    renderNav(); show();
  } catch (e) { document.getElementById("view").replaceChildren(el("div", {class: "callout bad"}, String(e.message || e))); }
})();
