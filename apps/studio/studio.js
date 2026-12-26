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
    gb_title: "Guidance for this stage", gb_now: "Do now (you)", gb_sys: "The system and your AI do", gb_judge: "Needs your judgement",
    step0_btn: "Connect a brain", signed_in: "signed in",
    cp_paused: "Paused — Brain Quota Exhausted", cp_stopped: "Stopped — the brain reported an error", cp_running: "A brain is working",
    cp_window: "A brain is working in its own window",
    cp_intro: "Progress is saved: the project files and the checkpoint keep what was done. Continue from the same point:",
    cp_resume: "Resume with the same brain", cp_switch: "Switch brain and continue", cp_clear: "Dismiss", cp_reason: "Reason",
    cp_stage: "Stage", cp_when: "Saved",
    p_home: "What to do now", p_journey: "All steps", p_assistant: "AI task", p_checks: "All problems", p_approvals: "My approvals",
    p_tools: "All tools", p_activity: "Activity", p_projects: "Projects", p_settings: "Settings", p_help: "Help", p_report: "Report a problem",
    c_home: "One thing at a time", c_journey: "All 13 stages, from idea to revision",
    c_assistant: "Read or change the task before your AI gets it", c_checks: "Everything the last check found",
    c_approvals: "Only you can decide these", c_tools: "Every OS command, as a form", c_activity: "Running jobs and logged runs",
    c_projects: "Open, create or switch projects", c_settings: "Language, tools and keys", c_help: "Guide, words and answers",
    c_report: "Save a scrubbed description of a problem",
    stage_of: "Step {n} of {total}",
    done_when: "Done when", if_skip: "If you skip it",
    btn_check_stage: "Check this stage",
    btn_open_sub: "Open the submission folder", passed_n: "stages passed",
    never_checked: "Not checked yet. Press 'Check this stage' to see where you stand.",
    problems_n: "{n} problem(s) to fix", no_problems: "No saved problems for this stage.",
    all_done_t: "All stages passed", all_done: "The package is ready. You submit it on the journal's website yourself: the OS never submits.",
    open: "Open", show_folder: "Show in folder", view: "View", hide: "Hide", copy: "Copy", copied: "Copied",
    copy_task: "Copy as AI task", playbook: "Playbook (full instructions for the AI)", key_files: "Key files",
    missing: "missing", found: "found", items_n: "{n} file(s)",
    ask_ai_stage: "Ask AI to do this stage",
    a_s1: "Pick your assistant",
    a_s2: "Open the project in it",
    installed: "Installed", not_installed: "Not installed", get_it: "How to get it", open_project: "Open project",
    run_bg: "Run in background", reads: "Reads", rules_ok: "Rule file present", rules_missing: "Rule file missing",
    skills_ok: "Skills installed", skills_missing: "Skills not installed", task: "Task for the assistant",
    task_hint: "You can edit it. It always ends with the safety rules: the AI never approves and never edits ledgers.",
    extra: "Anything to add for the AI? (optional)", rebuild: "Rebuild task", for_stage: "For stage",
    bg_note: "Background runs use the permissions you set in that tool. Output appears in Activity.",
    ide_copied: "Opened. The task is on your clipboard: paste it into the agent panel.",
    opened: "Opened in a new window.", checks_saved: "Problems from the last check", run_full: "Check this stage now",
    run_live: "Preview without saving", reader: "Reader checks", reader_d: "What an editor sees: internal codes, workflow words, long paragraphs, words inside figures.",
    one_verifier: "Run one verifier", run: "Run", warnings: "Warnings (do not block)", blockers: "Problems",
    pass_live: "All checks pass for this stage.", fix_by_hand: "Fix by hand", checking: "Checking… this can take a minute on a big project.",
    ap_intro: "An approval is your personal sign-off. The app prepares everything; you confirm in a small secure window by typing one sentence and your passphrase. That window is what proves a human decided, so an AI assistant cannot approve for you.",
    approved: "Approved", needs_you: "Needs you", stale: "Changed since: approve again",
    checklist: "You will confirm", packet: "Review packet", make_packet: "Prepare packet",
    other_decisions: "Other decisions only you can make", open_window: "Open secure window",
    window_opened: "A small secure window has opened. Answer its questions there and come back: this page updates by itself.",
    t_everyday: "Everyday", t_proposal: "Proposal", t_literature: "Literature", t_data: "Data", t_analysis: "Analysis",
    t_writing: "Writing and submission", t_records: "Records", t_setup: "Setup",
    network: "internet", careful: "Careful: changes stages", browse: "Browse…", jobs: "Jobs (this session)",
    no_jobs: "No jobs yet. Start one from Tools, Checks or Home.", runs: "Logged runs (from RUN_LOG)", no_runs: "No logged runs yet.",
    finished_ok: "Finished",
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
    make_shortcut: "Create shortcut", s_about: "About",
    h_start: "Getting started (5 steps)", h_words: "Words used in the app", h_faq: "Questions", h_safety: "How your work stays safe",
    h1: "Create or open a project.", h2: "On 'What to do now', give the task to your AI.",
    h3: "When the AI has finished, press 'Check now'.", h4: "If something is still open, copy the message for your AI, paste it into the chat, and check again.",
    h5: "When a step needs you, read the summary and approve. Then the next step opens.",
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
    check_started: "Check started. Watch it in the panel.",
    proposal_note: "The approved proposal text is locked by its fingerprint.",
    loading_project: "Reading your project…", col_when: "When", col_cmd: "Command", col_result: "Result", col_secs: "Seconds", turn_on: "Turn on", turn_off: "Turn off",
    hr_open_brief: "Open Human Review brief", hr_analyse: "Check my changes", hr_signoff: "Sign off final manuscript",
    sub_latex: "Build the PDF files", sub_pack: "Build the upload package",
    hl_title: "Hermes Local Learning (always-on, this computer only)",
    hl_desc: "Captures your scrubbed corrections locally and proposes versioned rules after repeated patterns. Nothing ever leaves this computer.",
    hl_guidance: "Rule or correction to remember", hl_pattern: "Optional regex anti-pattern", hl_record: "Save local lesson",
    hl_propose: "Refresh proposals", hl_pin: "Pin active rules to this project", hl_pinned: "Rules pinned for mid-study stability",
    hl_proposals: "Rule proposals & active rules", hl_none: "No rule proposals yet (repeat a lesson twice to propose a rule).",
    hl_accept: "Accept in secure window", hl_reject: "Reject", hl_rollback: "Roll back in secure window",
    more: "More",
    less: "Less",
    steps_done: "{n} of {total} steps done",
    f1_t: "Give the work to your AI",
    f1_d: "Choose the AI you use. The app has already written the full task for it.",
    f1_ide: "Open {n} and copy the task",
    f1_cli: "Start {n} with the task",
    f1_other: "Copy the task",
    other_ai: "Another AI",
    copy_only: "Only copy the task",
    f1_hint_ide: "Then paste it into the chat with {k} and press Enter. The AI works by itself and ends with a short report.",
    f1_hint_cli: "It opens in its own window and starts to work. It ends with a short report.",
    f1_hint_other: "Open the project folder in your AI tool, paste the task into its chat with {k} and press Enter.",
    copy_folder: "Copy the folder path",
    f2_t: "Check the work",
    f2_d: "Press this when the AI says it has finished. The app looks for itself and does not rely on what the AI says.",
    f2_btn: "Check now",
    f2_left: "{n} thing(s) still open",
    f2_left_d: "This is normal. Paste the message below into the same chat and the AI goes on. Then check again.",
    to_fill: "not filled in yet: {what}",
    f2_copy: "Copy the message for my AI",
    f2_again: "Check again",
    f2_new: "New chat? Give the whole task again",
    f2_all: "Show all {n}",
    f3_t: "Read and approve",
    f3_d: "The checks pass. Now a person must decide. Read the short summary, then approve in a small secure window: you answer a few questions there and sign with your passphrase.",
    f3_read: "Read the summary",
    f3_ok: "Approve",
    f4_t: "Open the next step",
    f4_d: "You have approved. One last check opens the next step.",
    f4_auto: "The next step opens by itself when the check passes: {s}",
    redo: "Do this again",
    f_you: "Your part in this step",
    f_ai: "What the AI does",
    f_about: "More about this step",
    h1_t: "Read the paper and change what you want",
    h1_d: "Only you edit the paper in this step. Start with the guide, then edit the text in your own editor.",
    h1_open: "Open the paper",
    h2_t: "Check my changes",
    h2_d: "Press this after every round of changes. You can do as many rounds as you like.",
    h3_t: "Sign off",
    h3_d: "When you are happy with the text, sign off in the secure window. The paper is frozen then.",
    ch_t: "Changed after it was finished: {s}", ch_d: "Files of this step are different now. If you changed them on purpose, write the reason in a few words; only the affected steps open again. If not, put the old files back.", ch_why: "What did you change, and why?", ch_btn: "Open it again",
    up_t: "Update this project",
    up_d: "This project was made with an older version. One click updates it; your files stay as they are.",
    step_ok: "Step finished. Next: {s}",
    step_ready: "The checks pass. Now it is your turn to approve.",
    copy_out: "Copy output",
    copy_ai: "Copy for my AI",
    out_needs: "Needs attention",
    ap_now: "Waiting for you",
    ap_none: "Nothing is waiting for you. When a step needs your approval, it appears here.",
    ap_done: "Already approved",
    ap_later: "Comes later",
    ap_go: "Finish the work of this step first",
    show_n: "Show {n} lines", other_app: "Open in another app",
    tl_all: "All tools are installed.",
    tl_confirm: "The missing free tools are downloaded from their official pages and installed for your user account only. This can take some minutes. Continue?", tl_missing: "{n} tool(s) missing",
    tl_install: "Install what is missing",
    tl_by_hand: "By hand:",
    tl_opt: "Optional",
    tl_services: "Online services (optional)",
    tl_after: "The list below is updated when the installation ends.",
    tools_find: "Find a tool, for example: figure",
    none_found: "No AI tool was found on this computer. Install one, or use any AI chat that can open a folder.",
    login_hint: "If it asks you to log in:",
    loading: "Opening…", now_do: "What to do now:",
    err_gone: "The app has stopped or was closed. Open Q1 Research Studio again. Your project files are safe.",
    err_do: "Do what the message says and try again. Not clear? Press 'Copy' and paste it into your AI's chat.",
    err_bug: "This is a fault in the app, not in your work. Try once more. If it comes back, press 'Copy' and describe it under More, Report a problem.",
    try_again: "Try again", copy_failed_t: "Copy it by hand", copy_failed: "This computer did not let the app copy. The text below is already selected: press {k}.",
    seconds: "{n} s", stopped: "Stopped. Nothing is lost: start it again when you like.", show_out: "Show what it is doing",
    check_crashed: "The check could not finish, so nothing was recorded. The last lines are in the panel below.",
    dmg_t: "This project's record file is damaged", dmg_d: "Your paper, data and ledgers are separate files and are not touched. Only the file that remembers which steps are done can not be read.",
    dmg_do: "Get the last saved copy back: copy the message below for your AI, or give it to whoever helps you with the computer. Then press 'Try again'.",
    dmg_msg: "Only restore this one file from its last saved copy (git, or a backup). Do not write a new one by hand and change nothing else. If there is no saved copy, stop and tell me.",
    damaged: "damaged", other_project: "Open another project",
    idea_l: "Your idea, in your own words", idea_p: "For example: does shade reduce wheat yield in Bangladesh? I can use public weather data.",
    note_l: "Your own instruction for the AI (optional)", note_p: "It is copied together with the text below. For example: do the second point first.",
    note_task_p: "It goes to the AI together with the task.",
    imp_t: "Bring in your written proposal", imp_d: "Choose your proposal file (Word, PDF, .md or .txt). It is copied into the project; your own file is not changed.",
    imp_btn: "Choose my proposal file", imp_skip: "I have no file: write it with the AI",
    f2_pasted: "Copied. Paste it into your AI's chat. When the AI has finished, press 'Check again'.",
    yours_n: "Only you can do this ({n})", yours_all: "The AI has done its part. The rest is yours.",
    key_first: "First time only: the window asks you to choose a passphrase (four or more random words). Write it on paper. You type it for every decision, and nobody can recover it.",
    win_wait: "Waiting for your answer in the other window…", win_none: "No window opened? Open a terminal in the project folder and type:", win_done: "I have answered",
    ai_t: "Write the statement about AI use yourself", ai_d: "Nobody writes this for you. The window shows what the journal asks, where the text goes and your log of AI use.", ai_btn: "Show what the journal asks",
    prop_need: "Approve the proposal",
    copy_all_ai: "Copy everything for my AI", dom_general: "General (any field)", dom_hint: "Not sure? Leave it on General.",
    new_first: "Start your first project", need_name: "Give the project a name first.",
    tl_reason: "Last try:", tl_done_restart: "Installed, but not found yet. Close the app and open it again.",
    skip_nav: "Skip to the work"
  },
  bn: {
    gb_title: "এই ধাপের নির্দেশনা", gb_now: "এখন করুন (আপনি)", gb_sys: "সিস্টেম আর আপনার AI যা করে", gb_judge: "আপনার বিচার লাগে",
    step0_btn: "একটি brain যুক্ত করুন", signed_in: "sign in করা আছে",
    cp_paused: "বিরতি — Brain-এর quota শেষ", cp_stopped: "থেমেছে — brain একটি ত্রুটি জানিয়েছে", cp_running: "একটি brain কাজ করছে",
    cp_window: "একটি brain নিজের উইন্ডোতে কাজ করছে",
    cp_intro: "অগ্রগতি সংরক্ষিত: প্রজেক্টের ফাইল আর checkpoint-এ যা হয়েছে তা আছে। একই জায়গা থেকে চালিয়ে যান:",
    cp_resume: "একই brain দিয়ে আবার শুরু", cp_switch: "brain বদলে চালিয়ে যান", cp_clear: "সরিয়ে দিন", cp_reason: "কারণ",
    cp_stage: "ধাপ", cp_when: "সংরক্ষিত",
    brand_sub: "Q1 রিসার্চ OS", project: "প্রজেক্ট", language: "ভাষা", refresh: "রিফ্রেশ", stop: "থামান", close: "বন্ধ",
    p_home: "এখন কী করবেন", p_journey: "সব ধাপ", p_assistant: "AI-এর কাজ", p_checks: "সব সমস্যা", p_approvals: "আমার অনুমোদন",
    p_tools: "সব টুল", p_activity: "কার্যক্রম", p_projects: "প্রজেক্ট", p_settings: "সেটিংস", p_help: "সাহায্য", p_report: "সমস্যা জানান",
    c_home: "একবারে একটা কাজ", c_journey: "আইডিয়া থেকে সংশোধন পর্যন্ত ১৩টি ধাপ",
    c_assistant: "AI-কে দেওয়ার আগে কাজটা পড়ুন বা বদলান", c_checks: "শেষ যাচাইয়ে যা যা পাওয়া গেছে",
    c_approvals: "এগুলো শুধু আপনি ঠিক করবেন", c_tools: "OS-এর প্রতিটি command, ফর্ম হিসেবে", c_activity: "চলমান কাজ আর লগ করা রান",
    c_projects: "প্রজেক্ট খুলুন, তৈরি করুন বা বদলান", c_settings: "ভাষা, টুল আর key", c_help: "নির্দেশিকা, শব্দ আর উত্তর",
    c_report: "একটি সমস্যার পরিষ্কার-করা বিবরণ সেভ করুন",
    stage_of: "{total}টির মধ্যে ধাপ {n}",
    done_when: "কখন শেষ", if_skip: "বাদ দিলে কী হয়",
    btn_check_stage: "এই ধাপ check করুন",
    btn_open_sub: "Submission ফোল্ডার খুলুন", passed_n: "ধাপ পাস",
    never_checked: "এখনও check হয়নি। কোথায় আছেন জানতে 'এই ধাপ check করুন' চাপুন।",
    problems_n: "ঠিক করার মতো {n}টি সমস্যা", no_problems: "এই ধাপের কোনো সংরক্ষিত সমস্যা নেই।",
    all_done_t: "সব ধাপ পাস", all_done: "প্যাকেজ তৈরি। জার্নালের ওয়েবসাইটে আপনি নিজে জমা দেবেন: OS কখনো জমা দেয় না।",
    open: "খুলুন", show_folder: "ফোল্ডারে দেখান", view: "দেখুন", hide: "লুকান", copy: "কপি", copied: "কপি হয়েছে",
    copy_task: "AI-এর কাজ হিসেবে কপি", playbook: "Playbook (AI-এর জন্য পূর্ণ নির্দেশনা)", key_files: "মূল ফাইল",
    missing: "নেই", found: "আছে", items_n: "{n}টি ফাইল",
    ask_ai_stage: "AI-কে এই ধাপ করতে বলুন",
    a_s1: "সহকারী বেছে নিন",
    a_s2: "প্রজেক্টটি তাতে খুলুন",
    installed: "ইনস্টল আছে", not_installed: "ইনস্টল নেই", get_it: "কোথায় পাবেন", open_project: "প্রজেক্ট খুলুন",
    run_bg: "পেছনে চালান", reads: "পড়ে", rules_ok: "নিয়মের ফাইল আছে", rules_missing: "নিয়মের ফাইল নেই",
    skills_ok: "Skills ইনস্টল আছে", skills_missing: "Skills ইনস্টল নেই", task: "সহকারীর জন্য কাজ",
    task_hint: "চাইলে বদলাতে পারেন। শেষে সবসময় নিরাপত্তার নিয়ম থাকে: AI কখনো অনুমোদন দেয় না, ledger হাতে বদলায় না।",
    extra: "AI-কে আর কিছু বলবেন? (ঐচ্ছিক)", rebuild: "কাজ আবার তৈরি", for_stage: "কোন ধাপের জন্য",
    bg_note: "পেছনের রান ওই টুলে আপনার দেওয়া অনুমতি মেনে চলে। Output কার্যক্রম পাতায় দেখা যায়।",
    ide_copied: "খোলা হয়েছে। কাজটি clipboard-এ আছে: agent প্যানেলে পেস্ট করুন।",
    opened: "নতুন উইন্ডোতে খোলা হয়েছে।", checks_saved: "শেষ check-এর সমস্যা", run_full: "এখনই এই ধাপ check করুন",
    run_live: "সেভ না করে দেখুন", reader: "পাঠকের চোখে যাচাই", reader_d: "সম্পাদক যা দেখবেন: অভ্যন্তরীণ কোড, কাজের শব্দ, লম্বা অনুচ্ছেদ, চিত্রের ভেতরের লেখা।",
    one_verifier: "একটি verifier চালান", run: "চালান", warnings: "সতর্কতা (আটকায় না)", blockers: "সমস্যা",
    pass_live: "এই ধাপের সব check পাস করছে।", fix_by_hand: "হাতে ঠিক করুন", checking: "যাচাই হচ্ছে… বড় প্রজেক্টে এক মিনিট লাগতে পারে।",
    ap_intro: "অনুমোদন মানে আপনার নিজের সম্মতি। অ্যাপ সব প্রস্তুত করে; আপনি একটি ছোট নিরাপদ উইন্ডোতে একটি বাক্য আর আপনার passphrase লিখে নিশ্চিত করেন। ওই উইন্ডোই প্রমাণ করে যে একজন মানুষ সিদ্ধান্ত নিয়েছেন, তাই AI সহকারী আপনার হয়ে অনুমোদন দিতে পারে না।",
    approved: "অনুমোদিত", needs_you: "আপনার অপেক্ষায়", stale: "পরে বদলেছে: আবার অনুমোদন করুন",
    checklist: "আপনি যা নিশ্চিত করবেন", packet: "রিভিউ প্যাকেট", make_packet: "প্যাকেট তৈরি",
    other_decisions: "আর যে সিদ্ধান্ত শুধু আপনিই নিতে পারেন", open_window: "নিরাপদ উইন্ডো খুলুন",
    window_opened: "একটা ছোট নিরাপদ জানালা খুলেছে। সেখানে প্রশ্নের উত্তর দিয়ে ফিরে আসুন, এই পাতা নিজে থেকেই আপডেট হবে।",
    t_everyday: "প্রতিদিনের", t_proposal: "প্রস্তাব", t_literature: "সাহিত্য", t_data: "ডেটা", t_analysis: "বিশ্লেষণ",
    t_writing: "লেখা ও জমা", t_records: "রেকর্ড", t_setup: "সেটআপ",
    network: "ইন্টারনেট", careful: "সাবধান: ধাপ বদলায়", browse: "খুঁজুন…", jobs: "কাজ (এই সেশনে)",
    no_jobs: "এখনও কোনো কাজ নেই। টুল, যাচাই বা হোম থেকে শুরু করুন।", runs: "লগ করা রান (RUN_LOG থেকে)", no_runs: "এখনও কোনো লগ করা রান নেই।",
    finished_ok: "শেষ হয়েছে",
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
    make_shortcut: "শর্টকাট তৈরি", s_about: "পরিচিতি",
    h_start: "শুরু করার ৫টি ধাপ", h_words: "অ্যাপে ব্যবহৃত শব্দ", h_faq: "প্রশ্ন", h_safety: "আপনার কাজ কীভাবে নিরাপদ থাকে",
    h1: "একটা প্রজেক্ট তৈরি করুন বা খুলুন।", h2: "'এখন কী করবেন' পাতা থেকে কাজটা আপনার AI-কে দিন।",
    h3: "AI শেষ করলে 'এখন যাচাই করুন' চাপুন।", h4: "কিছু বাকি থাকলে AI-এর জন্য বার্তাটা কপি করে চ্যাটে পেস্ট করুন, তারপর আবার যাচাই করুন।",
    h5: "কোনো ধাপে আপনাকে লাগলে সারাংশ পড়ে অনুমোদন দিন। তারপর পরের ধাপ খুলবে।",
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
    check_started: "Check শুরু হয়েছে। প্যানেলে দেখুন।",
    proposal_note: "অনুমোদিত প্রস্তাবের লেখা তার fingerprint দিয়ে লক করা।",
    loading_project: "আপনার প্রজেক্ট পড়া হচ্ছে…", col_when: "কখন", col_cmd: "Command", col_result: "ফল", col_secs: "সেকেন্ড", turn_on: "চালু করুন", turn_off: "বন্ধ করুন",
    hr_open_brief: "হিউম্যান রিভিউ ব্রিফ খুলুন", hr_analyse: "আমার পরিবর্তন যাচাই করুন", hr_signoff: "চূড়ান্ত সাইন-অফ করুন",
    sub_latex: "PDF ফাইল তৈরি করুন", sub_pack: "জমা দেওয়ার প্যাকেজ তৈরি করুন",
    hl_title: "Hermes স্থানীয় শিক্ষা (সর্বদা চালু, শুধু এই কম্পিউটারে)",
    hl_desc: "আপনার পরিষ্কার-করা সংশোধনগুলো স্থানীয়ভাবে রাখে এবং একই শিক্ষা বারবার এলে নিয়মের প্রস্তাব দেয়। কিছুই বাইরে পাঠানো হয় না।",
    hl_guidance: "মনে রাখার মতো নিয়ম বা সংশোধন", hl_pattern: "ঐচ্ছিক regex প্যাটার্ন", hl_record: "স্থানীয় শিক্ষা সেভ করুন",
    hl_propose: "প্রস্তাব রিফ্রেশ করুন", hl_pin: "সক্রিয় নিয়ম প্রজেক্টে পিন করুন", hl_pinned: "গবেষণার স্থিরতার জন্য নিয়ম পিন করা আছে",
    hl_proposals: "নিয়মের প্রস্তাব ও সক্রিয় নিয়ম", hl_none: "এখনও কোনো নিয়মের প্রস্তাব নেই (একই শিক্ষা ২ বার হলে প্রস্তাব তৈরি হয়)।",
    hl_accept: "নিরাপদ উইন্ডোতে গ্রহণ", hl_reject: "বাতিল", hl_rollback: "নিরাপদ উইন্ডোতে ফিরিয়ে নিন",
    more: "আরও",
    less: "কম দেখান",
    steps_done: "{total}টির মধ্যে {n}টি ধাপ শেষ",
    f1_t: "কাজটা আপনার AI-কে দিন",
    f1_d: "আপনি যে AI ব্যবহার করেন সেটা বেছে নিন। পুরো কাজটা অ্যাপ আগেই লিখে রেখেছে।",
    f1_ide: "{n} খুলুন, কাজটা কপি হবে",
    f1_cli: "কাজটা দিয়ে {n} চালু করুন",
    f1_other: "কাজটা কপি করুন",
    other_ai: "অন্য AI",
    copy_only: "শুধু কাজটা কপি করুন",
    f1_hint_ide: "তারপর চ্যাটে {k} দিয়ে পেস্ট করে Enter চাপুন। AI নিজে কাজ করবে, শেষে ছোট একটা রিপোর্ট দেবে।",
    f1_hint_cli: "এটা নিজের জানালায় খুলে কাজ শুরু করবে। শেষে ছোট একটা রিপোর্ট দেবে।",
    f1_hint_other: "আপনার AI টুলে প্রজেক্টের ফোল্ডারটা খুলুন, চ্যাটে {k} দিয়ে কাজটা পেস্ট করে Enter চাপুন।",
    copy_folder: "ফোল্ডারের ঠিকানা কপি",
    f2_t: "কাজটা যাচাই করুন",
    f2_d: "AI কাজ শেষ বললে এটা চাপুন। অ্যাপ নিজে দেখে নেয়, AI-এর কথার ওপর ভরসা করে না।",
    f2_btn: "এখন যাচাই করুন",
    f2_left: "এখনও {n}টা জিনিস বাকি",
    f2_left_d: "এটা স্বাভাবিক। নিচের বার্তাটা একই চ্যাটে পেস্ট করুন, AI বাকিটা করবে। তারপর আবার যাচাই করুন।",
    to_fill: "এখনও লেখা হয়নি: {what}",
    f2_copy: "AI-এর জন্য বার্তাটা কপি করুন",
    f2_again: "আবার যাচাই করুন",
    f2_new: "নতুন চ্যাট? পুরো কাজটা আবার দিন",
    f2_all: "সব {n}টা দেখুন",
    f3_t: "পড়ুন আর অনুমোদন দিন",
    f3_d: "সব যাচাই পাস করেছে। এবার একজন মানুষের সিদ্ধান্ত লাগবে। ছোট সারাংশটা পড়ুন, তারপর একটা ছোট নিরাপদ জানালায় কয়েকটা প্রশ্নের উত্তর দিয়ে আপনার passphrase দিয়ে সই করুন।",
    f3_read: "সারাংশ পড়ুন",
    f3_ok: "অনুমোদন দিন",
    f4_t: "পরের ধাপ খুলুন",
    f4_d: "আপনি অনুমোদন দিয়েছেন। শেষ একটা যাচাই করলেই পরের ধাপ খুলবে।",
    f4_auto: "যাচাই পাস করলে পরের ধাপ নিজে থেকেই খুলবে: {s}",
    redo: "আবার করুন",
    f_you: "এই ধাপে আপনার কাজ",
    f_ai: "AI যা করবে",
    f_about: "এই ধাপ সম্পর্কে আরও",
    h1_t: "পেপারটা পড়ুন, যা বদলাতে চান বদলান",
    h1_d: "এই ধাপে পেপার শুধু আপনি বদলাবেন। আগে নির্দেশিকাটা দেখুন, তারপর নিজের editor-এ লেখা ঠিক করুন।",
    h1_open: "পেপার খুলুন",
    h2_t: "আমার পরিবর্তন যাচাই করুন",
    h2_d: "প্রতিবার বদলানোর পর এটা চাপুন। যতবার খুশি করা যায়।",
    h3_t: "সাইন-অফ করুন",
    h3_d: "লেখা নিয়ে সন্তুষ্ট হলে নিরাপদ জানালায় সাইন-অফ করুন। তখন পেপারটা স্থির হয়ে যাবে।",
    ch_t: "শেষ হওয়ার পর বদলেছে: {s}", ch_d: "এই ধাপের ফাইল এখন আগের মতো নেই। ইচ্ছা করে বদলালে অল্প কথায় কারণ লিখুন, শুধু প্রভাবিত ধাপগুলো আবার খুলবে। না হলে আগের ফাইল ফিরিয়ে আনুন।", ch_why: "কী বদলেছেন আর কেন?", ch_btn: "আবার খুলুন",
    up_t: "প্রজেক্টটা আপডেট করুন",
    up_d: "প্রজেক্টটা পুরোনো সংস্করণে তৈরি। এক ক্লিকে আপডেট হবে, আপনার ফাইল যেমন আছে তেমনই থাকবে।",
    step_ok: "ধাপ শেষ। এরপর: {s}",
    step_ready: "সব যাচাই পাস। এবার আপনার অনুমোদনের পালা।",
    copy_out: "লেখাগুলো কপি করুন",
    copy_ai: "AI-এর জন্য কপি করুন",
    out_needs: "দেখা দরকার",
    ap_now: "আপনার অপেক্ষায়",
    ap_none: "এখন আপনার জন্য কিছু অপেক্ষা করছে না। কোনো ধাপে অনুমোদন লাগলে এখানে দেখাবে।",
    ap_done: "অনুমোদন দেওয়া হয়েছে",
    ap_later: "পরে আসবে",
    ap_go: "আগে এই ধাপের কাজ শেষ করুন",
    show_n: "{n}টা লাইন দেখান", other_app: "অন্য অ্যাপে খুলুন",
    tl_all: "সব টুল ইনস্টল আছে।",
    tl_confirm: "যে ফ্রি টুলগুলো নেই সেগুলো তাদের অফিসিয়াল পাতা থেকে নামিয়ে শুধু আপনার অ্যাকাউন্টে ইনস্টল হবে। কয়েক মিনিট লাগতে পারে। চালিয়ে যাবেন?", tl_missing: "{n}টা টুল নেই",
    tl_install: "যা নেই তা ইনস্টল করুন",
    tl_by_hand: "নিজে করতে হবে:",
    tl_opt: "ঐচ্ছিক",
    tl_services: "অনলাইন সেবা (ঐচ্ছিক)",
    tl_after: "ইনস্টল শেষ হলে নিচের তালিকা নিজে থেকেই বদলে যাবে।",
    tools_find: "টুল খুঁজুন, যেমন: figure",
    none_found: "এই কম্পিউটারে কোনো AI টুল পাওয়া যায়নি। একটা ইনস্টল করুন, অথবা ফোল্ডার খুলতে পারে এমন যেকোনো AI চ্যাট ব্যবহার করুন।",
    login_hint: "লগ ইন করতে বললে:",
    loading: "খোলা হচ্ছে…", now_do: "এখন কী করবেন:",
    err_gone: "অ্যাপটা থেমে গেছে বা বন্ধ হয়েছে। Q1 Research Studio আবার খুলুন। আপনার প্রজেক্টের ফাইল নিরাপদ আছে।",
    err_do: "বার্তায় যা বলা আছে তা করে আবার চেষ্টা করুন। বুঝতে না পারলে 'কপি' চেপে আপনার AI-এর চ্যাটে পেস্ট করুন।",
    err_bug: "এটা অ্যাপের ত্রুটি, আপনার কাজের নয়। আরেকবার চেষ্টা করুন। আবার হলে 'কপি' চাপুন, তারপর আরও > সমস্যা জানান পাতায় লিখুন।",
    try_again: "আবার চেষ্টা", copy_failed_t: "হাতে কপি করুন", copy_failed: "এই কম্পিউটার অ্যাপকে কপি করতে দেয়নি। নিচের লেখা বাছাই করাই আছে: {k} চাপুন।",
    seconds: "{n} সেকেন্ড", stopped: "থামানো হয়েছে। কিছু হারায়নি, যখন খুশি আবার চালান।", show_out: "কী করছে দেখুন",
    check_crashed: "যাচাই শেষ হতে পারেনি, তাই কিছু লেখা হয়নি। শেষ লাইনগুলো নিচের প্যানেলে আছে।",
    dmg_t: "এই প্রজেক্টের রেকর্ড ফাইল নষ্ট হয়েছে", dmg_d: "আপনার পেপার, ডেটা আর ledger আলাদা ফাইল, সেগুলোতে হাত পড়েনি। শুধু কোন ধাপ শেষ তা মনে রাখার ফাইলটা পড়া যাচ্ছে না।",
    dmg_do: "শেষ সেভ করা কপিটা ফিরিয়ে আনুন: নিচের বার্তা কপি করে আপনার AI-কে দিন, বা যিনি কম্পিউটারে সাহায্য করেন তাঁকে দিন। তারপর 'আবার চেষ্টা' চাপুন।",
    dmg_msg: "শুধু এই একটা ফাইল তার শেষ সেভ করা কপি (git বা backup) থেকে ফিরিয়ে আনো। হাতে নতুন করে লিখো না, আর কিছু বদলিও না। সেভ করা কপি না থাকলে থামো আর আমাকে জানাও।",
    damaged: "নষ্ট", other_project: "অন্য প্রজেক্ট খুলুন",
    idea_l: "আপনার আইডিয়া, নিজের ভাষায়", idea_p: "যেমন: ছায়া কি বাংলাদেশে গমের ফলন কমায়? আমি উন্মুক্ত আবহাওয়ার ডেটা ব্যবহার করতে পারি।",
    note_l: "AI-এর জন্য আপনার নিজের নির্দেশ (ঐচ্ছিক)", note_p: "নিচের লেখার সঙ্গে একসাথে কপি হবে। যেমন: আগে দ্বিতীয়টা করো।",
    note_task_p: "কাজের সঙ্গে এটাও AI-এর কাছে যাবে।",
    imp_t: "আপনার লেখা প্রস্তাবটা আনুন", imp_d: "প্রস্তাবের ফাইল বেছে নিন (Word, PDF, .md বা .txt)। প্রজেক্টে একটা কপি যাবে, আপনার ফাইল বদলাবে না।",
    imp_btn: "আমার প্রস্তাবের ফাইল বাছুন", imp_skip: "ফাইল নেই: AI-এর সঙ্গে লিখব",
    f2_pasted: "কপি হয়েছে। আপনার AI-এর চ্যাটে পেস্ট করুন। AI শেষ করলে 'আবার যাচাই করুন' চাপুন।",
    yours_n: "এটা শুধু আপনিই পারেন ({n}টা)", yours_all: "AI-এর কাজ শেষ। বাকিটা আপনার।",
    key_first: "শুধু প্রথমবার: জানালাটা একটা passphrase বাছতে বলবে (চার বা তার বেশি এলোমেলো শব্দ)। কাগজে লিখে রাখুন। প্রতিটি সিদ্ধান্তে এটা লিখতে হবে, হারালে কেউ ফেরাতে পারবে না।",
    win_wait: "অন্য জানালায় আপনার উত্তরের অপেক্ষা…", win_none: "জানালা খোলেনি? প্রজেক্ট ফোল্ডারে terminal খুলে লিখুন:", win_done: "উত্তর দিয়েছি",
    ai_t: "AI ব্যবহারের কথাটা নিজে লিখুন", ai_d: "এটা কেউ আপনার হয়ে লিখবে না। জানালায় দেখাবে জার্নাল কী চায়, কোথায় লিখবেন, আর আপনার AI ব্যবহারের লগ।", ai_btn: "জার্নাল কী চায় দেখুন",
    prop_need: "প্রস্তাব অনুমোদন দিন",
    copy_all_ai: "সব একসাথে AI-এর জন্য কপি করুন", dom_general: "সাধারণ (যেকোনো বিষয়)", dom_hint: "নিশ্চিত না হলে সাধারণ রেখে দিন।",
    new_first: "আপনার প্রথম প্রজেক্ট শুরু করুন", need_name: "আগে প্রজেক্টের একটা নাম দিন।",
    tl_reason: "শেষ চেষ্টা:", tl_done_restart: "ইনস্টল হয়েছে, কিন্তু এখনও পাওয়া যাচ্ছে না। অ্যাপটা বন্ধ করে আবার খুলুন।",
    skip_nav: "সরাসরি কাজে যান"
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
    else if (k === "on") e.addEventListener("click", ev => { try { const r = v(ev); if (r && r.catch) r.catch(problem); } catch (err) { problem(err); } });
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
  let r, data;
  try { r = await fetch(path, opts); } catch (e) { throw Object.assign(new Error(t("err_gone")), {todo: ""}); }
  try { data = await r.json(); } catch (e) { data = {error: String(r.status)}; }
  if (!r.ok) throw Object.assign(new Error(data.error || r.status), {todo: t(r.status >= 500 ? "err_bug" : r.status === 403 ? "err_gone" : "err_do")});
  return data;
}
/* Every error: the message, what to do now, a copy button. It stays until the reader closes it. */
const errorParts = (e) => { const todo = e.todo === undefined ? t("err_bug") : e.todo;
  return [el("div", {}, String(e.message || e)), todo ? el("div", {class: "todo"}, el("b", {}, t("now_do") + " "), todo) : null]; };
const clearProblems = () => document.querySelectorAll("#toasts .bad").forEach(n => n.remove());
function problem(e) {
  if (typeof e === "string") e = {message: e, todo: t("err_do")};
  const box = document.getElementById("toasts"), text = String(e.message || e);
  clearProblems();
  const n = el("div", {class: "toast bad", role: "alert"}, errorParts(e), el("div", {class: "row"},
    el("button", {class: "btn small", on: ev => copyText(text, ev.currentTarget)}, t("copy")), el("button", {class: "btn small", on: () => n.remove()}, t("close"))));
  box.append(n);
}
function toast(text, kind) {
  if (kind === "bad") return problem(text);
  const n = el("div", {class: "toast " + (kind || "")}, text);
  document.getElementById("toasts").append(n);
  setTimeout(() => n.remove(), 4000);
}
/* The browser first, then the computer's own clipboard, then by hand with the text already selected. Never a false "Copied". */
async function copyText(text, btn) {
  let ok = false;
  try { await navigator.clipboard.writeText(text); ok = true; } catch (e) { try { ok = (await api("/api/clipboard", {text})).copied; } catch (e2) { ok = false; } }
  if (!ok) {
    const area = el("textarea", {rows: 10, readonly: true, "aria-label": t("copy_failed_t")}); area.value = text;
    await modal(done => { setTimeout(() => { area.focus(); area.select(); }); return [el("h2", {}, t("copy_failed_t")), el("p", {}, t("copy_failed", {k: COPY_KEY})), area,
      el("div", {class: "row"}, el("button", {class: "btn primary", on: () => done()}, t("close")))]; });
  } else if (btn && btn.isConnected) { const old = [...btn.childNodes]; if (!btn.dataset.copied) { btn.dataset.copied = 1; btn.replaceChildren(t("copied")); setTimeout(() => { btn.replaceChildren(...old); delete btn.dataset.copied; }, 1500); } }
  else toast(t("copied"), "ok");
  return ok;
}
const copyBtn = (text, label) => el("button", {class: "btn small", on: e => copyText(typeof text === "function" ? text() : text, e.currentTarget)}, icon("copy"), t(label || "copy"));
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
  const wrap = document.getElementById("modal"), box = document.getElementById("modalBox"), from = document.activeElement;
  return new Promise(resolve => {
    const done = v => { wrap.hidden = true; box.replaceChildren(); wrap.onkeydown = null; resolve(v); if (from && from.isConnected) from.focus({preventScroll: true}); };
    box.replaceChildren(...build(done).filter(Boolean));
    wrap.hidden = false;
    const title = box.querySelector("h2");
    wrap.setAttribute("aria-label", title ? title.textContent : t("view"));
    const stops = () => [...box.querySelectorAll("button, a[href], input, textarea, select, summary")].filter(x => !x.disabled && x.offsetParent);
    wrap.onkeydown = e => {
      if (e.key === "Escape") { e.stopPropagation(); done(); }
      if (e.key !== "Tab") return;
      const all = stops(), i = all.indexOf(document.activeElement);  // Tab stays inside the box
      if (e.shiftKey ? i <= 0 : i === all.length - 1) { e.preventDefault(); all[e.shiftKey ? all.length - 1 : 0].focus(); }
    };
    (box.querySelector(".btn.primary") || box).focus();
  });
}
const confirmBox = (title, text) => modal(done => [el("h2", {}, title), el("p", {class: "muted"}, text),
  el("div", {class: "row"}, el("button", {class: "btn", on: () => done(false)}, t("cancel")),
    el("button", {class: "btn primary", on: () => done(true)}, t("yes")))]);

// ------------------------------------------------------------------ state
const S = {ticket: 0, overview: null, guide: null, catalog: null, page: "home", stageSel: null, agentSel: localStorage.getItem("ros_agent") || ""};
const G = (stage) => (S.guide && S.guide.stages[stage] && (S.guide.stages[stage][lang] || S.guide.stages[stage].en)) || {};
const stageTitle = (id) => G(id).title || (S.overview && S.overview.stages.find(s => s.id === id)?.name) || id;
const PAGES = [["home", "home"], ["journey", "journey"], ["approvals", "approvals"], ["settings", "settings"], ["help", "help"]];
const MORE = [["checks", "checks"], ["assistant", "assistant"], ["tools", "tools"], ["activity", "activity"], ["projects", "projects"], ["report", "report"]];
const NEEDS_PROJECT = new Set(["home", "journey", "checks", "approvals", "activity", "tools", "assistant"]);

function renderNav() {
  const nav = document.getElementById("nav"), ov = S.overview;
  const inMore = MORE.some(([id]) => id === S.page), open = S.more || inMore;
  const item = ([id, ic]) => {
    const b = el("button", {class: S.page === id ? "on" : "", "aria-current": S.page === id ? "page" : null, on: () => go(id)}, icon(ic), el("span", {}, t("p_" + id)));
    if (ov && ov.project && id === "approvals" && ov.next_step === "approve") b.append(el("span", {class: "count you"}, "1"));
    return b;
  };
  const at = [...nav.children].indexOf(document.activeElement);
  nav.replaceChildren(...PAGES.map(item),
    el("button", {class: "more", "aria-expanded": String(!!open), on: () => { S.more = !open; if (inMore && open) go("home"); else renderNav(); }}, icon("everyday"), el("span", {}, t(open ? "less" : "more"))),
    ...(open ? MORE.map(item) : []));
  if (at >= 0) (nav.querySelector(".on") && !nav.children[at] ? nav.querySelector(".on") : nav.children[at]).focus({preventScroll: true});
}
function applyStatic() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-t]").forEach(n => n.textContent = t(n.dataset.t));
  if (S.overview) document.getElementById("brandSub").textContent = `${t("brand_sub")} ${S.overview.version}`;
  document.getElementById("projectName").textContent = S.overview && S.overview.project ? S.overview.name : t("no_project");
}
async function loadBase() {
  [S.overview, S.guide, S.catalog] = await Promise.all([api("/api/overview"), S.guide || api("/api/guide"), S.catalog || api("/api/catalog")]);
  applyStatic(); renderNav();
}
async function refreshOverview(fresh) { S.overview = await api("/api/overview" + (fresh ? "?fresh=1" : "")); applyStatic(); renderNav(); }

function go(page, opts) {
  S.page = page;
  clearProblems();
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
  if (NEEDS_PROJECT.has(S.page) && S.overview.damaged) { v.replaceChildren(damagedCard()); return; }
  v.replaceChildren(el("div", {class: "empty"}, el("div", {class: "spin", style: "margin:0 auto 10px"}), t("loading")));
  const box = el("div"), ticket = ++S.ticket;  // a slow page must not overwrite the page the user moved to
  try { await VIEWS[S.page](box); if (ticket === S.ticket) v.replaceChildren(box); }
  catch (e) { if (ticket === S.ticket) v.replaceChildren(errorCard(e)); }
  if (ticket === S.ticket && document.activeElement === document.body) (v.querySelector("[data-first]") || v).focus({preventScroll: true});
}
function errorCard(e) {
  return el("div", {class: "card"}, el("div", {class: "callout bad"}, errorParts(e)), el("div", {class: "row", style: "margin-top:14px"},
    el("button", {class: "btn primary", on: () => S.ready ? show() : location.reload()}, t("try_again")), copyBtn(String(e.message || e))));
}
function damagedCard() {
  const ov = S.overview, text = `${ov.damaged}\n\n${t("dmg_msg")}`;
  return el("div", {class: "card now"}, el("h2", {class: "big"}, t("dmg_t")), el("p", {class: "lead"}, t("dmg_d")), el("p", {}, el("b", {}, t("now_do") + " "), t("dmg_do")),
    el("pre", {class: "doc"}, text), el("div", {class: "row", style: "margin-top:14px"}, el("button", {class: "btn primary big", on: e => copyText(text, e.currentTarget)}, icon("copy"), t("f2_copy")),
      el("button", {class: "btn", on: async () => { await refreshOverview(true); show(); }}, t("try_again")), el("button", {class: "btn ghost", on: () => go("projects")}, t("other_project"))));
}
function noProject() {
  return el("div", {class: "card empty"}, el("h2", {}, t("no_project")), el("p", {}, t("no_project_d")),
    el("button", {class: "btn primary", on: () => go("projects")}, t("go_projects")));
}

// ------------------------------------------------------------------ jobs (drawer)
let drawerJob = null, drawerSince = 0, pollTimer = null;
async function startJob(actionId, values, opts) {
  const action = [...S.catalog.actions].find(a => a.id === actionId);
  if (action && action.careful && !(await confirmBox(L(action, "label"), action.id === "setup-install" ? t("tl_confirm") : t("confirm_careful")))) return null;
  try {
    const job = await api("/api/jobs/start", {action: actionId, values: values || {}});
    openDrawer(job, opts);
    return job;
  } catch (e) { problem(e); return null; }
}
const jobName = job => L((S.catalog && S.catalog.actions.find(a => a.label === job.label)) || job, "label");
function openDrawer(job, opts) {
  drawerJob = job; drawerSince = 0; drawerJob.after = opts && opts.after; drawerJob.quiet = opts && opts.quiet;
  document.getElementById("drawer").hidden = !!drawerJob.quiet;
  document.getElementById("drawerTitle").textContent = jobName(job);
  document.getElementById("drawerSub").textContent = job.command;
  document.getElementById("drawerOut").textContent = "";
  poll();
}
const stopJob = async () => { if (drawerJob) { drawerJob.stopped = true; await api("/api/jobs/stop", {id: drawerJob.id}); } };
const busyBar = () => el("div", {class: "callout info busy", role: "status"}, el("span", {class: "spin"}), el("span", {class: "grow"}, t("checking"), " ", el("b", {"data-secs": true})),
  el("button", {class: "btn small", on: () => { document.getElementById("drawer").hidden = false; }}, t("show_out")), el("button", {class: "btn small", on: stopJob}, t("stop")));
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
      const secs = t("seconds", {n: Math.max(0, Math.round(Date.now() / 1000 - d.started))});
      pill.hidden = false; pill.replaceChildren(el("span", {class: "spin"}), `${jobName(d)} · ${secs}`);
      document.getElementById("drawerTitle").textContent = `${jobName(d)} · ${secs}`;
      document.querySelectorAll("[data-secs]").forEach(n => n.textContent = secs);
      pollTimer = setTimeout(poll, 700);
    } else {
      pill.hidden = true;
      drawerJob.code = d.code;
      const how = d.code === 0 ? t("finished_ok") : drawerJob.stopped ? t("stopped") : t("out_needs");
      document.getElementById("drawerTitle").textContent = `${d.code === 0 ? "✓" : "!"} ${jobName(d)}: ${how}`;
      if (!drawerJob.quiet || drawerJob.stopped) toast(`${jobName(d)}: ${how}`, d.code === 0 ? "ok" : "warn");
      const after = drawerJob.after;
      await refreshOverview(true);
      if (after) after(d); else if (["home", "checks", "journey", "approvals", "activity", "settings"].includes(S.page)) show();
    }
  } catch (e) { document.getElementById("jobPill").hidden = true; problem(e); }
}
const outText = () => document.getElementById("drawerOut").textContent.trimEnd();
document.getElementById("drawerCopy").addEventListener("click", e => copyText(outText(), e.currentTarget));
document.getElementById("drawerAI").addEventListener("click", e => copyText(
  `I ran this in the Q1 Research OS project ${(S.overview && S.overview.project) || ""}:\n${drawerJob ? drawerJob.command : ""}\n` +
  (drawerJob && drawerJob.code != null ? `It ended with exit code ${drawerJob.code}.` : "It is still running.") +
  ` Output:\n\n${outText().split("\n").slice(-200).join("\n")}\n\n` +
  "Explain in simple words what this means. If something failed, find the cause and fix it by the rules in AGENTS.md. " +
  "Never approve and never edit ledgers by hand." + inMyLanguage(), e.currentTarget));
document.getElementById("drawerClose").addEventListener("click", () => { document.getElementById("drawer").hidden = true; });
document.getElementById("drawerStop").addEventListener("click", () => stopJob().catch(problem));
document.getElementById("jobPill").addEventListener("click", () => { document.getElementById("drawer").hidden = false; });

const decided = () => JSON.stringify(["approved_at", "passed_at", "proposal_approved", "current", "items"].map(k => S.overview[k]));
/* The owner answers in another window. This page watches the record and goes on by itself; it decides nothing. */
async function secureWindow(actionId, values) {
  const r = await api("/api/secure-window", {action: actionId, values}), before = decided();
  let waiting = true, close = null;
  const watch = async () => { if (!waiting) return; try { await refreshOverview(); } catch (e) { return; } if (decided() !== before) close(); else if (waiting) setTimeout(watch, 2500); };
  setTimeout(watch, 2500);
  await modal(done => { close = done; return [el("h2", {}, icon("lock"), " ", t("open_window")), el("p", {}, t("window_opened")),
    S.overview.owner_key ? null : el("div", {class: "callout warn"}, t("key_first")),
    el("p", {class: "row left-row"}, el("span", {class: "spin"}), t("win_wait")),
    el("details", {class: "about"}, el("summary", {}, t("win_none")), el("div", {class: "row left-row"}, el("code", {}, r.command), copyBtn(r.command))),
    el("div", {class: "row"}, el("button", {class: "btn primary", on: () => done()}, t("win_done")))]; });
  waiting = false;
  await afterDecision(before);
}
async function afterDecision(before) {
  await refreshOverview(true);
  if (decided() === before) return;
  if (S.overview.next_step === "record" && S.page !== "home") { S.page = "home"; location.hash = "home"; renderNav(); }
  await show();
  if (S.overview.next_step === "record") { const b = document.querySelector("#view [data-record]"); if (b) b.click(); }  // no decision is left: only the check that opens the next step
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
      myNote() + "\nThen run the stage check again and report. Never approve and never edit ledgers by hand.";
    out.push(el("details", {class: "issue-group", open: i < 2 && kind !== "warn" ? true : null},
      el("summary", {}, el("span", {class: "sev " + (kind === "warn" ? "warn" : "")}), el("span", {class: "t"}, fix),
        el("span", {class: "chip " + (kind === "warn" ? "warn" : "bad")}, list.length)),
      el("ul", {}, list.slice(0, 30).map(itemLine), list.length > 30 ? el("li", {class: "muted"}, `… +${list.length - 30}`) : null),
      el("div", {class: "foot"}, kind !== "warn" ? copyBtn(task, "copy_task") : copyBtn(list.map(x => x.text).join("\n")))));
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
  const resume = async (agent) => { const r = await api("/api/agents/resume", {agent});
    if (r.job) openDrawer(r.job); else await opened(r, r.prompt); reload(); };
  const box = el("div", {class: "callout " + kind + " cp"},
    el("div", {class: "row"}, el("b", {style: "flex:1;font-size:15px"}, title),
      el("span", {class: "muted small"}, `${t("cp_stage")}: ${stageTitle(cp.stage)} · ${cp.agent_name} · ${t("cp_when")} ${ago(new Date(cp.updated * 1000).toISOString())}`)),
    cp.reason ? el("div", {class: "small", style: "margin-top:6px"}, el("b", {}, t("cp_reason") + ": "), el("code", {}, cp.reason)) : null);
  if (cp.status === "running") box.append(el("div", {class: "row", style: "margin-top:8px"}, el("button", {class: "btn small", on: async () => {
    const j = (await api("/api/jobs")).jobs.find(x => x.running && x.kind === "agent"); if (j) openDrawer(j); else reload(); }}, t("show_out"))));
  if (cp.status === "open_in_window") box.append(el("div", {class: "row", style: "margin-top:8px"}, el("button", {class: "btn ghost small", on: async () => { await api("/api/agents/checkpoint/clear", {}); reload(); }}, t("cp_clear"))));
  if (cp.status === "paused_quota" || cp.status === "stopped_error") {
    box.append(el("p", {class: "small", style: "margin:8px 0"}, t("cp_intro")),
      el("div", {class: "row"}, el("button", {class: "btn primary small", on: () => resume(cp.agent)}, icon("play"), t("cp_resume")),
        usable.length > 1 || (usable.length && usable[0].id !== cp.agent) ? [pick, el("button", {class: "btn small", on: () => resume(pick.value)}, t("cp_switch"))] : null,
        el("button", {class: "btn ghost small", on: async () => { await api("/api/agents/checkpoint/clear", {}); reload(); }}, t("cp_clear"))));
  }
  return box;
}
const inMyLanguage = () => lang === "bn" ? " Write to me in simple Bangla." : "";
const MAC = navigator.platform.startsWith("Mac"), PASTE_KEY = MAC ? "⌘V" : "Ctrl+V", COPY_KEY = MAC ? "⌘C" : "Ctrl+C";
const noteKey = () => `ros_note:${S.overview.project}:${S.overview.current}:${S.overview.items.length ? S.overview.blocked_at : ""}`;  // a new check: a new note
const myNote = () => { const n = (localStorage.getItem(noteKey()) || "").trim(); return n ? `\n\nFrom me, the researcher:\n${n}\n` : ""; };
/* The researcher's own words, kept per step and copied together with the task or the problems. */
function noteBox(label, hint) {
  const area = el("textarea", {class: "note", rows: 2, maxlength: 8000, placeholder: hint, "aria-label": label, "on:input": () => localStorage.setItem(noteKey(), area.value)});
  area.value = localStorage.getItem(noteKey()) || "";
  return el("label", {class: "field"}, el("span", {class: "small"}, el("b", {}, label)), area);
}
/* The AI was opened. An app that takes no task from outside gets it by paste: say so only when the copy really worked. */
async function opened(r, prompt) {
  if (r.paste && !r.copied) await copyText(prompt); else toast(r.paste ? t("ide_copied") : t("opened"), "ok");
}
/* One open item, with the file it names one click away. */
function itemLine(x) {
  const file = (x.text.match(/^([\w.-]+\/)*[\w.-]+\.(md|csv|bib|json|txt|py)(?=[:\s])/) || [])[0];
  return el("li", {}, easy(x.text), file ? [" ", el("button", {class: "link", "aria-label": `${t("open")} ${file}`, on: () => openRel(file)}, t("open"))] : null);
}
function ownerButton(you, main) {
  const a = S.catalog.human.find(h => h.id === you.id), ask = a.fields.some(f => f.required && !(f.name in you.values));
  return el("button", {class: main ? "btn you big" : "btn you small", on: () => { if (ask) { S.openHuman = a.id; go("approvals"); } else return secureWindow(a.id, you.values); }}, icon("lock"),
    you.values.stage === "proposal" ? t("prop_need") : L(a, "label"));
}
function ownerPart(mine, alone) {
  const acts = [...new Map(mine.filter(x => x.you.id).map(x => [JSON.stringify(x.you), x.you])).values()];
  return el("div", {class: "yours"}, el("h4", {}, "👤 ", t("yours_n", {n: mine.length})), el("ul", {}, mine.map(itemLine)),
    acts.length ? el("div", {class: "row"}, acts.map((y, i) => ownerButton(y, alone && !i))) : null);
}
const givenKey = () => `ros_given:${S.overview.project}:${S.overview.current}`;
function fixMessage(ov) {
  const items = ov.items.filter(x => !x.you), more = ov.blocked_count - ov.items.length + Math.max(0, items.length - 25);
  return `The check of the stage "${ov.current}" still finds ${items.length + ov.blocked_count - ov.items.length} open item(s) for you. Work in small steps: run \`rosctl next\`, ` +
    "fix only the first item, then run it again.\n\nOpen items:\n" +
    items.slice(0, 25).map(x => "- " + x.text + (x.fix ? `\n  How: ${x.fix}` : "")).join("\n") +
    (more > 0 ? `\n- and ${more} more (\`rosctl next\` lists them)` : "") + myNote() +
    `\n\nGo on until \`rosctl gate ${ov.current}\` passes. The same item fails twice: stop. Never approve and never edit ledgers by hand. ` +
    "At the end tell me in four short parts: what is done, what is not done and why, what you need from me, and what I should paste next." + inMyLanguage();
}
/* One numbered step: only the step that is due is open. */
function flowStep(n, state, title, body, done) {
  return el("li", {class: "fs " + state}, el("span", {class: "fn", "aria-hidden": "true"}, state === "done" ? "✓" : n),
    el("div", {class: "fb"}, el("h3", {}, title), state === "now" || state === "open" ? body : state === "done" ? done || null : null));
}
function progress(ov) {
  const passed = ov.stages.filter(s => s.passed && !s.stale).length;
  return el("div", {class: "progress"}, el("span", {class: "muted small"}, t("steps_done", {n: passed, total: ov.stages.length})),
    el("div", {class: "segs"}, ov.stages.map(s => el("button", {class: stageClass(s), tabindex: -1, title: `${s.position + 1}. ${stageTitle(s.id)}`, "aria-label": `${s.position + 1}. ${stageTitle(s.id)}`,
      on: () => go("journey", {stage: s.id})}))));
}
/* Step 1: pick the AI and hand it the task. */
function handOver(ov, d) {
  const usable = d.agents.filter(a => a.installed), names = [...usable, {id: "other", name: t("other_ai"), kind: "other"}];
  if (!names.some(a => a.id === S.agentSel)) S.agentSel = names[0].id;
  const box = el("div");
  const task = async () => (await api("/api/agents/task", {stage: ov.current, extra: ((localStorage.getItem(noteKey()) || "") + inMyLanguage()).trim(), handed_over: true})).prompt;
  const given = () => { S.again = ""; localStorage.setItem(givenKey(), Date.now()); show(); };
  const guard = fn => async (e) => { const b = e.currentTarget; b.disabled = true; try { await fn(b); } catch (err) { problem(err); } b.disabled = false; };
  const draw = () => {
    const a = names.find(x => x.id === S.agentSel), other = a.kind === "other";
    const idea = ov.current === "intake" && ov.track !== "B";
    box.replaceChildren(el("div", {}, noteBox(t(idea ? "idea_l" : "note_l"), t(idea ? "idea_p" : "note_task_p")), el("p", {class: "muted"}, t("f1_d")),
      usable.length ? null : el("div", {class: "callout warn", style: "margin-bottom:12px"}, t("none_found"), " ", el("button", {class: "btn small", on: () => go("assistant")}, t("get_it"))),
      names.length > 1 ? el("div", {class: "picks", role: "group"}, names.map(x => el("button", {class: "pickb" + (x.id === a.id ? " on" : ""), "aria-pressed": String(x.id === a.id),
        on: () => { S.agentSel = x.id; localStorage.setItem("ros_agent", x.id); draw(); }}, x.name.replace(" (agy)", "")))) : null,
      el("div", {class: "row"},
        el("button", {class: "btn primary big", on: guard(async () => {
          const text = await task();
          if (other) await copyText(text);
          else await opened(await api("/api/agents/open", {agent: a.id, prompt: text, stage: ov.current}), text);
          given(); })}, icon(other ? "copy" : "play"), t("f1_" + a.kind, {n: a.name.replace(" (agy)", "")})),
        other ? el("button", {class: "btn ghost", on: (e) => copyText(ov.project, e.currentTarget)}, t("copy_folder"))
          : el("button", {class: "btn ghost", on: guard(async () => { await copyText(await task()); given(); })}, t("copy_only")),
        a.can_background ? el("button", {class: "btn ghost", title: t("bg_note"), on: guard(async () => {
          openDrawer(await api("/api/agents/run", {agent: a.id, prompt: await task(), stage: ov.current})); given(); })}, t("run_bg")) : null),
      el("p", {class: "muted small"}, t("f1_hint_" + a.kind, {k: PASTE_KEY}), a.auth && !a.auth.signed_in && a.kind === "cli" ? ` ${t("login_hint")} ${a.auth.hint}` : "")));
  };
  draw();
  return box;
}
async function giveToAI(stage) { if (stage === S.overview.current) { S.again = givenKey(); go("home"); } else { S.taskStage = stage; go("assistant"); } }
const easy = text => text.replace(/placeholder '<?(.*?)>?'$/, (_, what) => t("to_fill", {what}));
const ticks = items => el("ul", {class: "ticks"}, (items || []).map(x => el("li", {}, x)));
function aboutStep(g) {
  return el("div", {class: "card about"}, el("h3", {}, t("f_you")), ticks(g.you),
    (g.judge || []).length ? el("p", {class: "small"}, el("b", {}, t("gb_judge") + ": "), g.judge.join(" ")) : null,
    el("details", {}, el("summary", {}, t("f_about")), el("h3", {}, t("f_ai")), ticks(g.ai),
      el("p", {}, el("b", {}, t("done_when") + ": "), g.done || ""), el("p", {}, el("b", {}, t("if_skip") + ": "), g.skip || "")));
}
/* Files changed after the step that proves them: never call that finished. */
function staleCard(ov) {
  const stale = ov.stages.filter(s => s.stale);
  if (!stale.length || ov.needs_migration || (ov.current !== "DONE" && !stale.some(s => s.approved))) return null;
  const why = el("input", {type: "text", placeholder: t("ch_why"), "aria-label": t("ch_why")});
  return el("div", {class: "card changed"}, el("h2", {}, t("ch_t", {s: stale.map(s => stageTitle(s.id)).join(", ")})), el("p", {class: "muted"}, t("ch_d")),
    el("div", {class: "pick"}, why, el("button", {class: "btn primary", on: () => { if (!why.value.trim()) { why.focus(); return; } startJob("change", {reason: why.value.trim()}); }}, t("ch_btn"))));
}
async function quietCheck(btn) {
  const before = S.overview, bar = busyBar(), row = btn.closest(".row") || btn;
  btn.disabled = true; row.after(bar);
  const job = await startJob("gate", {}, {quiet: true, after: d => {
    const ov = S.overview;
    if (ov.current !== before.current) toast(t("step_ok", {s: ov.current === "DONE" ? t("all_done_t") : stageTitle(ov.current)}), "ok");
    else if (ov.next_step === "approve") toast(t("step_ready"), "ok");
    else if (d.code !== 0 && !drawerJob.stopped && !(ov.blocked_at && ov.blocked_at !== before.blocked_at)) {  // it ended without a verdict: never silent
      problem({message: t("check_crashed"), todo: t("err_do")}); document.getElementById("drawer").hidden = false; }
    show();
  }});
  if (!job) { btn.disabled = false; bar.remove(); }
}
async function readPacket(stage) {
  const d = await api("/api/approvals"), a = d.approvals.find(x => x.stage === stage);
  if (a && a.packet_exists) return readDoc(a.packet);
  return startJob("packet", {stage}, {after: async (j) => { if (j.code === 0) { document.getElementById("drawer").hidden = true; readDoc((await api("/api/approvals")).approvals.find(x => x.stage === stage).packet); } }});
}
async function readBrief() {
  const rel = "review/HUMAN_REVIEW_BRIEF.md";
  if ((await api(`/api/doc?rel=${encodeURIComponent(rel)}`)).exists) return readDoc(rel);
  return startJob("human-review-brief", {}, {after: j => { if (j.code === 0) { document.getElementById("drawer").hidden = true; readDoc(rel); } }});
}

// ------------------------------------------------------------------ pages
const VIEWS = {
  async home(v) {
    const ov = S.overview;
    const passed = ov.stages.filter(s => s.passed && !s.stale).length;
    const changed = staleCard(ov);
    if (changed) v.append(changed);
    if (ov.current === "DONE") {
      if (changed) return;
      v.append(el("div", {class: "card hero done"}, el("div", {},
        el("span", {class: "chip ok"}, "✓ " + t("all_done_t")), el("h2", {}, t("all_done_t")), el("p", {class: "lead"}, t("all_done")),
        el("div", {class: "row"}, el("button", {class: "btn primary", on: () => openRel("submission/out", true)}, icon("open"), t("btn_open_sub")),
          el("button", {class: "btn", on: () => startJob("report")}, L((S.catalog && S.catalog.actions.find(a => a.id === "report")) || {label: "Final report", label_bn: "চূড়ান্ত রিপোর্ট"}, "label")))), ring(passed, ov.stages.length)));
      return;
    }
    if (ov.needs_migration) {
      v.append(el("div", {class: "card now"}, el("h2", {}, t("up_t")), el("p", {class: "muted"}, t("up_d")), el("button", {class: "btn primary big", on: () => startJob("migrate")}, t("up_t"))));
      return;
    }
    const g = G(ov.current), step = ov.next_step;
    const ag = await api(`/api/agents?lang=${lang}`);
    const cp = ag.checkpoint, banner = checkpointBanner(cp, ag.agents, () => show());
    v.append(progress(ov));
    if (banner) v.append(banner);
    const idx = ov.stages.findIndex(s => s.id === ov.current), after = ov.stages[idx + 1], list = el("ol", {class: "flow"});
    const nextLine = el("p", {class: "muted small"}, t("f4_auto", {s: after ? stageTitle(after.id) : t("all_done_t")}));
    const goOn = () => el("button", {class: "btn primary big", "data-record": true, on: e => quietCheck(e.currentTarget)}, t("f4_t"));
    if (ov.current === "human_review") {
      const due = step === "record" ? 5 : ov.items.length || ov.human_round === "needs_fixes" ? 3 : ov.human_round ? 4 : 1;
      const st = n => n === due ? "now" : "open", cls = (n, kind) => "btn" + (n === due ? ` ${kind || "primary"} big` : "");
      const mine = ov.items.filter(x => x.you), rest = ov.items.filter(x => !x.you);
      list.append(
        flowStep(1, st(1), t("h1_t"), el("div", {}, el("p", {class: "muted"}, t("h1_d")), el("div", {class: "row"},
          el("button", {class: cls(1), on: readBrief}, icon("doc"), t("hr_open_brief")),
          el("button", {class: "btn", on: () => openRel("manuscript/manuscript.md", true)}, icon("open"), t("h1_open"))))),
        flowStep(2, st(2), t("ai_t"), el("div", {}, el("p", {class: "muted"}, t("ai_d")), el("div", {class: "row"},
          el("button", {class: "btn", on: () => secureWindow("declare-ai", {})}, icon("lock"), t("ai_btn"))))),
        flowStep(3, st(3), t("h2_t"), el("div", {}, el("p", {class: "muted"}, t("h2_d")), mine.length ? ownerPart(mine) : null, rest.length ? issueGroups(rest, null, 3) : null, el("div", {class: "row"},
          el("button", {class: cls(3), on: () => startJob("human-review-analyse")}, icon("checks"), t("hr_analyse"))))),
        flowStep(4, st(4), t("h3_t"), el("div", {}, el("p", {class: "muted"}, t("h3_d")), el("div", {class: "row"},
          el("button", {class: cls(4, "you"), on: () => secureWindow("human-review-sign-off", {})}, icon("lock"), t("hr_signoff"))))));
      if (due === 5) list.append(flowStep(5, "now", t("f4_t"), el("div", {}, el("p", {class: "muted"}, t("f4_d")), goOn(), nextLine)));
    } else {
      const bring = ov.current === "intake" && ov.track === "B" && ov.proposal_blank && !S.noFile, plus = bring ? 1 : 0;
      const at = bring ? 0 : S.again === givenKey() ? 1 : {fix: 2, approve: 3, record: 4}[step] || (localStorage.getItem(givenKey()) || (cp && cp.status !== "finished" && cp.stage === ov.current) ? 2 : 1);
      const state = n => n < at ? "done" : n === at ? "now" : "later";
      if (bring) list.append(flowStep(1, "now", t("imp_t"), el("div", {}, el("p", {class: "muted"}, t("imp_d")), el("div", {class: "row"},
        el("button", {class: "btn primary big", on: async () => { const f = await api("/api/pick", {kind: "file"}); if (f.path) await startJob("import-proposal", {file: f.path}); }}, icon("doc"), t("imp_btn")),
        el("button", {class: "btn ghost", on: () => { S.noFile = true; show(); }}, t("imp_skip"))))));
      list.append(flowStep(1 + plus, state(1), t("f1_t"), at === 1 ? handOver(ov, ag) : null,
        at === 2 ? el("button", {class: "link", on: () => giveToAI(ov.current)}, step === "fix" ? t("f2_new") : t("redo")) : null));
      if (step === "fix" && at === 2) {
        const mine = ov.items.filter(x => x.you), ai = ov.items.filter(x => !x.you);
        const rest = el("div", {hidden: true}, issueGroups(ai)), said = el("p", {class: "muted small", role: "status"});
        const again = el("button", {class: ai.length || mine.some(x => x.you.id) ? "btn" : "btn primary big", on: e => quietCheck(e.currentTarget)}, icon("checks"), t("f2_again"));
        const give = el("button", {class: "btn primary big", on: async e => { if (await copyText(fixMessage(ov), e.currentTarget)) { said.textContent = t("f2_pasted"); again.className = "btn primary big"; give.className = "btn"; } }}, icon("copy"), t("f2_copy"));
        list.append(flowStep(2, "now", t("f2_left", {n: ov.blocked_count}), ai.length ? el("div", {}, el("p", {class: "muted"}, t("f2_left_d")),
          el("ul", {class: "left"}, ai.slice(0, 3).map(itemLine)), noteBox(t("note_l"), t("note_p")),
          el("div", {class: "row"}, give, again,
            ai.length > 3 ? el("button", {class: "btn ghost", on: e => { rest.hidden = !rest.hidden; e.currentTarget.textContent = rest.hidden ? t("f2_all", {n: ai.length}) : t("hide"); }}, t("f2_all", {n: ai.length})) : null), said, rest,
          mine.length ? ownerPart(mine) : null)
          : el("div", {}, el("p", {class: "muted"}, t("yours_all")), ownerPart(mine, true), el("div", {class: "row", style: "margin-top:12px"}, again))));
      } else {
        list.append(flowStep(2 + plus, state(2), t("f2_t"), el("div", {}, el("p", {class: "muted"}, t("f2_d")),
          el("div", {class: "row"}, el("button", {class: "btn primary big", on: e => quietCheck(e.currentTarget)}, icon("checks"), t("f2_btn"))), ov.needs_approval ? null : nextLine)));
      }
      if (ov.needs_approval || at === 4) list.append(flowStep(3, state(3), t("f3_t"), el("div", {}, el("p", {class: "muted"}, t("f3_d")), ov.owner_key ? null : el("div", {class: "callout warn", style: "margin-bottom:12px"}, t("key_first")), el("div", {class: "row"},
        el("button", {class: "btn", on: () => readPacket(ov.current)}, icon("doc"), t("f3_read")),
        el("button", {class: "btn you big", on: () => secureWindow("approve", {stage: ov.current})}, icon("lock"), t("f3_ok"))))));
      if (at === 4) list.append(flowStep(4, "now", t("f4_t"), el("div", {}, el("p", {class: "muted"}, t("f4_d")), goOn(), nextLine)));
    }
    v.append(el("div", {class: "card now"}, el("span", {class: "eyebrow"}, t("stage_of", {n: idx + 1, total: ov.stages.length})),
      el("h2", {class: "big"}, g.title || ov.current), el("p", {class: "lead"}, g.plain || ""), list,
      ov.current === "submission" ? el("div", {class: "row sub"}, el("button", {class: "btn small", on: () => startJob("export-latex", {compile: true})}, t("sub_latex")),
        el("button", {class: "btn small", on: () => startJob("build-pack", {})}, t("sub_pack")), el("button", {class: "btn small", on: () => openRel("submission/out", true)}, t("btn_open_sub"))) : null));
    v.append(aboutStep(g));
  },

  async journey(v) {
    const ov = S.overview;
    const sel = S.stageSel || (ov.current === "DONE" ? "revision" : ov.current);
    const list = el("div", {class: "card stage-list"}, ov.stages.map(s => el("button", {class: "stage-item " + stageClass(s) + (s.id === sel ? " on" : "") + (s.id === ov.current ? " cur" : ""),
      on: () => { S.stageSel = s.id; show(); }}, el("span", {class: "n"}, s.passed && !s.stale ? "✓" : s.position + 1),
      el("span", {class: "nm"}, stageTitle(s.id), el("small", {}, s.stale ? t("stale") : s.passed ? "✓ " + ago(ov.passed_at[s.id]) : s.id === ov.current ? t("current") : "")),
      s.needs_approval ? el("span", {title: t("p_approvals")}, s.approved ? "✓🔒" : "🔒") : null)));
    const d = await api(`/api/stage?id=${sel}`);
    const g = G(sel);
    const detail = el("div", {});
    detail.append(el("div", {class: "card"},
      el("div", {class: "row"}, el("span", {class: "chip accent"}, t("stage_of", {n: ov.stages.find(s => s.id === sel).position + 1, total: ov.stages.length})),
        d.passed ? el("span", {class: "chip ok"}, "✓ PASS") : null, d.needs_approval ? el("span", {class: "chip " + (d.approved ? "ok" : "you")}, "🔒 " + (d.approved ? t("approved") : t("needs_you"))) : null),
      el("h2", {style: "font-size:22px;margin:10px 0 4px"}, g.title || d.name), el("p", {class: "lead", style: "margin:0 0 14px;color:var(--ink-2)"}, g.plain || ""),
      el("div", {class: "row"}, sel === ov.current ? el("button", {class: "btn primary", on: () => go("home")}, t("p_home")) : null,
        sel !== "human_review" && sel !== ov.current ? el("button", {class: "btn", on: () => giveToAI(sel)}, icon("assistant"), t("ask_ai_stage")) : null,
        d.passed || sel === ov.current ? el("button", {class: "btn", on: () => startJob("gate", {stage: sel})}, icon("checks"), t("btn_check_stage")) : null)), aboutStep(g));
    if (d.items.length) detail.append(el("div", {class: "card"}, el("h2", {}, t("problems_n", {n: d.items.length})), ...issueGroups(d.items, null, 4)));
    detail.append(el("details", {class: "card fold"}, el("summary", {}, t("key_files")), el("ul", {class: "clean files"}, d.files.map(f => el("li", {},
      el("span", {class: "fdot " + (f.exists ? "ok" : "")}), el("span", {class: "path"}, f.pattern),
      el("span", {class: "muted small"}, f.exists ? (f.pattern.includes("*") ? t("items_n", {n: f.count}) : t("found")) : t("missing")),
      f.exists ? el("button", {class: "btn small", on: () => !f.pattern.includes("*") && f.first.endsWith(".md") ? readDoc(f.first) : openRel(f.first, f.pattern.includes("*"))}, t(f.pattern.includes("*") ? "show_folder" : "open")) : null)))));
    const pb = el("div", {class: "doc", hidden: true});
    const pbBtn = el("button", {class: "btn small"}, t("view")), pbCopy = copyBtn(() => pb.textContent); pbCopy.hidden = true;
    pbBtn.addEventListener("click", async () => {
      if (pb.hidden) { const r = await api(`/api/doc?playbook=${encodeURIComponent(d.playbook.split("/").pop())}`); pb.textContent = r.text; pb.hidden = pbCopy.hidden = false; pbBtn.textContent = t("hide"); }
      else { pb.hidden = pbCopy.hidden = true; pbBtn.textContent = t("view"); }
    });
    detail.append(el("div", {class: "card"}, el("div", {class: "row"}, el("h2", {style: "margin:0;flex:1"}, t("playbook")), pbCopy, pbBtn), el("div", {style: "height:10px"}), pb));
    v.append(el("div", {class: "journey"}, list, detail));
  },

  async assistant(v) {
    const d = await api(`/api/agents?lang=${lang}`);
    const ov = S.overview;
    const banner = checkpointBanner(d.checkpoint, d.agents, () => show());
    if (banner) v.append(banner);
    if (!d.agents.some(a => a.installed)) v.append(step0Card(d.agents));
    const colors = {antigravity: "linear-gradient(135deg,#4285f4,#34a853)", claude: "linear-gradient(135deg,#d97757,#b85a3c)",
      opencode: "linear-gradient(135deg,#0f766e,#22c55e)", codex: "linear-gradient(135deg,#111,#555)"};
    if (!S.agentSel || !d.agents.find(a => a.id === S.agentSel && a.installed)) S.agentSel = (d.agents.find(a => a.installed) || d.agents[0]).id;
    const taskArea = el("textarea", {rows: 16});
    const stageSel = el("select", {}, ov.stages.map(s => el("option", {value: s.id}, `${s.position + 1}. ${stageTitle(s.id)}`)));
    stageSel.value = S.taskStage || (ov.current === "DONE" ? "revision" : ov.current);
    const extra = el("input", {type: "text", placeholder: t("extra")});
    const rebuild = async () => { const r = await api("/api/agents/task", {stage: stageSel.value, extra: extra.value}); taskArea.value = r.prompt; };
    stageSel.addEventListener("change", rebuild);
    const cards = el("div", {class: "agents"});
    const drawCards = () => cards.replaceChildren(...d.agents.map(a => {
      const files = Object.entries(a.rule_files);
      return el("div", {class: "card agent" + (a.id === S.agentSel ? " sel" : ""), on: () => { S.agentSel = a.id; localStorage.setItem("ros_agent", a.id); drawCards(); }},
        el("div", {class: "head"}, el("div", {class: "av", style: `background:${colors[a.id]}`}, a.name[0]),
          el("div", {}, el("button", {class: "nm pick-agent", "aria-pressed": String(a.id === S.agentSel)}, a.name), el("div", {class: "mk"}, a.maker))),
        el("div", {class: "row chips"}, el("span", {class: "chip " + (a.installed ? "ok" : "")}, a.installed ? "✓ " + t("installed") : t("not_installed")),
          a.installed && a.auth && a.auth.signed_in ? el("span", {class: "chip ok"}, "✓ " + t("signed_in")) : null),
        a.installed && a.auth && !a.auth.signed_in && a.auth.hint ? el("div", {class: "small muted"}, t("login_hint"), " ", a.auth.hint) : null,
        el("div", {class: "small muted"}, L(a, "how")),
        el("div", {class: "small"}, t("reads") + ": ", files.map(([f, ok], i) => [i ? ", " : "", el("span", {class: ok ? "" : "muted", title: ok ? t("rules_ok") : t("rules_missing")}, (ok ? "✓ " : "✗ ") + f)]),
          " · ", el("span", {class: a.skills_installed ? "" : "muted"}, a.skills_installed ? "✓ " + t("skills_ok") : "✗ " + t("skills_missing"))),
        el("div", {class: "row"},
          a.installed ? el("button", {class: "btn small" + (a.id === S.agentSel ? " primary" : ""), on: async (e) => { e.stopPropagation();
            await opened(await api("/api/agents/open", {agent: a.id, prompt: taskArea.value, stage: stageSel.value}), taskArea.value); }},
            icon("open"), t("open_project")) : el("a", {class: "btn small", href: a.url, target: "_blank", rel: "noopener noreferrer"}, t("get_it")),
          a.can_background ? el("button", {class: "btn small", title: t("bg_note"), on: async (e) => { e.stopPropagation();
            openDrawer(await api("/api/agents/run", {agent: a.id, prompt: taskArea.value, stage: stageSel.value})); }},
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
      el("div", {style: "flex:1 1 220px"}, el("h2", {style: "margin:0"}, `${t("checks_saved")}: ${stageTitle(ov.current)}`),
        el("div", {class: "muted small"}, ov.blocked_at ? ago(ov.blocked_at) : t("never_checked"))),
      el("button", {class: ov.items.length ? "btn" : "btn primary", on: () => checkStage()}, icon("checks"), t("run_full")),
      el("button", {class: "btn", on: async () => { const box = document.getElementById("liveBox"); box.replaceChildren(el("div", {class: "empty"}, el("div", {class: "spin", style: "margin:0 auto 10px"}), t("checking")));
        try { const r = await api("/api/next"); box.replaceChildren(...reportView(r.report)); } catch (e) { box.replaceChildren(el("div", {class: "callout bad"}, errorParts(e))); } }}, t("run_live"))),
      ov.items.length ? el("div", {style: "margin-top:14px"}, noteBox(t("note_l"), t("note_p")), el("button", {class: "btn primary", on: e => copyText(fixMessage(ov), e.currentTarget)}, icon("copy"), t("copy_all_ai"))) : null,
      el("div", {id: "liveBox"}, ov.items.length ? issueGroups(ov.items) : el("p", {class: "muted"}, ov.blocked_at ? t("no_problems") : t("never_checked")))));
    const readerBox = el("div");
    v.append(el("div", {class: "card"}, el("div", {class: "row"}, el("div", {style: "flex:1"}, el("h2", {style: "margin:0"}, t("reader")), el("div", {class: "muted small"}, t("reader_d"))),
      el("button", {class: "btn", on: async () => { readerBox.replaceChildren(el("div", {class: "spin"})); try { readerBox.replaceChildren(...reportView(await api("/api/reader"))); } catch (e) { readerBox.replaceChildren(el("div", {class: "callout bad"}, errorParts(e))); } }}, icon("play"), t("run"))), readerBox));
    const checkAction = S.catalog.actions.find(a => a.id === "check");
    const sel = el("select", {}, checkAction.fields[0].choices.map(c => el("option", {value: c}, c)));
    v.append(el("div", {class: "card"}, el("h2", {}, t("one_verifier")), el("p", {class: "muted small"}, L(checkAction, "help")),
      el("div", {class: "row"}, sel, el("button", {class: "btn", on: () => startJob("check", {what: sel.value})}, icon("play"), t("run")))));
  },

  async approvals(v) {
    const d = await api("/api/approvals");
    const ov = S.overview, title = a => a.stage === "proposal" ? (lang === "bn" ? "প্রস্তাব" : "Proposal") : stageTitle(a.stage);
    const due = d.approvals.filter(a => !a.approved && (a.stale || a.current)), later = d.approvals.filter(a => !a.approved && !due.includes(a)), done = d.approvals.filter(a => a.approved);
    v.append(el("span", {class: "eyebrow"}, t("ap_now")));
    if (!due.length) v.append(el("div", {class: "card empty"}, t("ap_none")));
    for (const a of due) {
      const ready = a.stale || a.stage === "proposal" || ov.next_step === "approve" || a.stage === "human_review";
      const card = el("div", {class: "card now"}, el("h2", {class: "big"}, title(a)), a.stale ? el("div", {class: "callout warn"}, t("stale")) : null,
        a.stage === "proposal" ? el("p", {class: "muted"}, t("proposal_note")) : null);
      if (ready) card.append(el("p", {class: "muted"}, t("ap_intro")), ov.owner_key ? "" : el("div", {class: "callout warn", style: "margin-bottom:12px"}, t("key_first")), el("div", {class: "row"},
        a.packet ? el("button", {class: "btn", on: () => readPacket(a.stage)}, icon("doc"), t("f3_read")) : null,
        a.packet ? el("button", {class: "btn ghost", on: () => startJob("packet", {stage: a.stage}, {after: () => show()})}, t("make_packet")) : null,
        el("button", {class: "btn you big", on: () => secureWindow(a.stage === "human_review" ? "human-review-sign-off" : "approve", a.stage === "human_review" ? {} : {stage: a.stage})}, icon("lock"), t("f3_ok"))));
      else card.append(el("p", {class: "muted"}, t("ap_go")), el("button", {class: "btn primary", on: () => go("home")}, t("p_home")));
      if (a.checklist.length) card.append(el("details", {class: "about"}, el("summary", {}, `${t("checklist")} (${a.checklist.length})`), el("ul", {class: "ticks small"}, a.checklist.map(c => el("li", {title: c.id}, c.text)))));
      v.append(card);
    }
    const names = (list, mark) => el("ul", {class: "clean plain"}, list.map(a => el("li", {}, el("span", {class: "mark"}, mark), title(a), a.approved_at && mark === "✓" ? el("span", {class: "muted small"}, ago(a.approved_at)) : null)));
    v.append(el("div", {class: "grid2", style: "margin-top:16px"}, done.length ? el("div", {class: "card"}, el("h2", {}, t("ap_done")), names(done, "✓")) : null, later.length ? el("div", {class: "card"}, el("h2", {}, t("ap_later")), names(later, "·")) : null));
    const cards = S.catalog.human.filter(h => h.id !== "approve").map(h => [h.id, actionCard(h, true)]), want = cards.find(([id]) => id === S.openHuman);
    v.append(el("details", {class: "card fold", style: "margin-top:16px", open: !!want}, el("summary", {}, t("other_decisions")), el("div", {class: "tools"}, cards.map(c => c[1]))));
    if (want) { want[1].open = true; setTimeout(() => { want[1].scrollIntoView({block: "center"}); want[1].querySelector("summary").focus(); }, 60); S.openHuman = null; }
  },

  async tools(v) {
    const groups = ["everyday", "proposal", "literature", "data", "analysis", "writing", "records", "setup"];
    const gi = {everyday: "everyday", proposal: "doc", literature: "search", data: "data", analysis: "chart", writing: "doc", records: "record", setup: "gear"};
    const wrap = el("div", {class: "tool-groups"});
    const find = el("input", {type: "text", placeholder: t("tools_find"), "aria-label": t("tools_find"), "on:input": () => {
      const q = find.value.trim().toLowerCase();
      for (const grp of wrap.children) {
        let any = false;
        for (const card of grp.querySelectorAll("details.tool")) { card.hidden = !!q && !card.dataset.find.includes(q); any = any || !card.hidden; }
        grp.hidden = !any;
      }
    }});
    v.append(el("div", {class: "find"}, icon("search"), find));
    for (const g of groups) {
      const acts = S.catalog.actions.filter(a => a.group === g);
      if (!acts.length) continue;
      wrap.append(el("div", {}, el("div", {class: "eyebrow", style: "margin-bottom:10px"}, t("t_" + g)), el("div", {class: "tools"}, acts.map(a => actionCard(a, false, gi[g])))));
    }
    v.append(wrap);
  },

  async activity(v) {
    const [j, r] = await Promise.all([api("/api/jobs"), api("/api/runs")]);
    v.append(el("div", {class: "card"}, el("h2", {}, t("jobs")), j.jobs.length ? el("ul", {class: "clean jobs"}, j.jobs.map(x => el("li", {}, el("button", {class: "jobrow", on: () => openDrawer(x)},
      x.running ? el("span", {class: "spin"}) : el("span", {class: "chip " + (x.code === 0 ? "ok" : "bad")}, x.code === 0 ? "✓" : x.code),
      el("div", {class: "jl"}, el("b", {}, jobName(x)), el("code", {}, x.command)), el("span", {class: "muted small"}, ago(new Date(x.started * 1000).toISOString())))))) : el("p", {class: "muted"}, t("no_jobs"))));
    const when = iso => { const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleString(lang === "bn" ? "bn-BD" : "en-GB", {dateStyle: "medium", timeStyle: "short"}); };
    v.append(el("div", {class: "card"}, el("div", {class: "row"}, el("h2", {class: "grow"}, t("runs")), r.runs.length ? copyBtn(r.runs.map(x => [x.timestamp_utc, x.exit_code, x.duration_s, x.command, x.notes].join("\t")).join("\n")) : null), r.runs.length ? el("div", {style: "overflow:auto;max-height:560px"}, el("table", {class: "runs"},
      el("tr", {}, el("th", {style: "width:170px"}, t("col_when")), el("th", {}, t("col_cmd")), el("th", {style: "width:90px"}, t("col_result")), el("th", {style: "width:90px"}, t("col_secs"))),
      r.runs.map(row => el("tr", {}, el("td", {style: "white-space:nowrap"}, when(row.timestamp_utc)), el("td", {class: "mono"}, row.command || "", row.notes ? el("div", {class: "muted small"}, row.notes) : null),
        el("td", {}, el("span", {class: "chip " + (row.exit_code === "0" ? "ok" : "bad")}, row.exit_code === "0" ? "✓ 0" : row.exit_code)),
        el("td", {}, row.duration_s || ""))))) : el("p", {class: "muted"}, t("no_runs"))));
  },

  async projects(v) {
    const d = await api("/api/projects");
    const open = async path => { await api("/api/projects/open", {path}); S.stageSel = null; S.noFile = false; await refreshOverview(true); go("home"); };
    const recent = el("div", {class: "card"}, el("h2", {}, t("recent")), el("div", {class: "projects"}, d.projects.map(p => el("div", {class: "card proj" + (p.current ? " cur" : "")},
      el("div", {class: "row"}, el("b", {style: "flex:1"}, p.name), p.current ? el("span", {class: "chip accent"}, t("current")) : null, !p.exists || p.damaged ? el("span", {class: "chip bad"}, t(p.exists ? "damaged" : "missing")) : null),
      el("div", {class: "p"}, p.path), p.exists && p.stage ? el("div", {class: "small muted"}, p.needs_migration ? t("up_t") : t("stage_now", {s: p.stage === "DONE" ? "✓" : stageTitle(p.stage)}), ` · ${p.passed}/${(S.catalog && S.catalog.stages.length) || 13}`) : null,
      el("div", {class: "row"}, p.exists ? el("button", {class: "btn small", "aria-label": `${t("open_btn")} ${p.name}`, on: () => open(p.path)}, t("open_btn")) : null,
        el("button", {class: "btn small ghost", "aria-label": `${t("forget")}: ${p.name}`, on: async () => { await api("/api/projects/forget", {path: p.path}); show(); }}, t("forget")))))));
    const enter = go_ => ({"on:keydown": e => { if (e.key === "Enter" && !e.isComposing) go_.click(); }});
    // open existing
    const openBtn = el("button", {class: "btn", on: () => open(openPath.value)}, t("open_btn"));
    const openPath = el("input", {type: "text", "aria-label": t("path"), placeholder: d.home + "/research/my-project", ...enter(openBtn)});
    const existing = el("div", {class: "card"}, el("h2", {}, t("open_existing")), el("div", {class: "field"}, el("label", {}, t("path")),
      el("div", {class: "pick"}, openPath, el("button", {class: "btn", on: async () => { const r = await api("/api/pick", {kind: "folder"}); if (r.path) { openPath.value = r.path; await open(r.path); } }}, t("browse")), openBtn)));
    // create new
    const create = el("button", {class: "btn primary big", on: async () => {
      if (!name.value.trim()) { problem({message: t("need_name"), todo: ""}); name.focus(); return; }
      create.disabled = true;
      try { await api("/api/projects/create", {parent: parent.value, name: name.value, track: trackB.checked ? "B" : "A", domain: domain.value});
        S.noFile = false; toast("✓ " + name.value, "ok"); await refreshOverview(true); go("home"); } finally { create.disabled = false; } }}, t("create"));
    const name = el("input", {type: "text", placeholder: "my-first-study", "data-first": true, "aria-label": t("name"), ...enter(create)});
    const parent = el("input", {type: "text", value: d.home + "/research", "aria-label": t("location")});
    const domain = el("select", {"aria-label": t("domain")}, d.domains.map(x => el("option", {value: x}, x === "_template" ? t("dom_general") : x)));
    const trackA = el("input", {type: "radio", name: "track", value: "A", checked: true}), trackB = el("input", {type: "radio", name: "track", value: "B"});
    const fresh = el("div", {class: "card"}, el("h2", {}, t(d.projects.length ? "new_project" : "new_first")),
      el("div", {class: "field"}, el("label", {}, t("name")), name),
      el("div", {class: "field"}, el("label", {}, t("track_t")), el("div", {class: "choice"},
        el("label", {}, trackA, el("b", {}, t("track_a")), el("span", {class: "small muted"}, t("track_a_d"))),
        el("label", {}, trackB, el("b", {}, t("track_b")), el("span", {class: "small muted"}, t("track_b_d"))))),
      el("div", {class: "grid2"}, el("div", {class: "field"}, el("label", {}, t("location")), el("div", {class: "pick"}, parent,
          el("button", {class: "btn", on: async () => { const r = await api("/api/pick", {kind: "folder"}); if (r.path) parent.value = r.path; }}, t("browse")))),
        el("div", {class: "field"}, el("label", {}, t("domain")), domain, el("span", {class: "hint"}, t("dom_hint")))), create);
    v.append(...(d.projects.length ? [recent, fresh, existing] : [fresh, existing]));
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
    const own = tools.tools.filter(x => !x.service), gone = own.filter(x => !x.found && x.group !== "large");
    const row = x => el("li", {}, el("span", {class: "mark " + (x.found ? "ok" : x.group === "large" ? "" : "bad")}, x.found ? "✓" : x.group === "large" ? "·" : "!"),
      el("div", {class: "tl"}, el("b", {}, x.id), x.group === "large" && !x.found ? el("span", {class: "chip"}, t("tl_opt")) : null, el("div", {class: "small muted"}, x.purpose),
        !x.found && x.last ? el("div", {class: "small reason"}, el("b", {}, t("tl_reason") + " "), x.last === "installed" ? t("tl_done_restart") : x.last.split(". Do it by hand:")[0], " ", el("button", {class: "link", on: e => copyText(`${x.id}: ${x.last}`, e.currentTarget)}, t("copy"))) : null,
        !x.found && x.step && (!x.auto || x.last) ? el("div", {class: "small"}, t("tl_by_hand"), " ", x.step.startsWith("http") ? el("a", {href: x.step, target: "_blank", rel: "noopener noreferrer"}, x.step) : el("code", {}, x.step), " ", el("button", {class: "link", on: e => copyText(x.step, e.currentTarget)}, t("copy"))) : null));
    v.append(el("div", {class: "card", style: "margin-top:16px"}, el("div", {class: "row"}, el("h2", {style: "margin:0;flex:1"}, t("s_tools")),
        el("span", {class: "chip " + (gone.length ? "warn" : "ok")}, gone.length ? t("tl_missing", {n: gone.length}) : "✓ " + t("tl_all"))),
      gone.length ? el("div", {}, el("div", {class: "row", style: "margin:12px 0 4px"}, el("button", {class: "btn primary", on: () => startJob("setup-install")}, t(gone.some(x => x.last) ? "try_again" : "tl_install"))), el("p", {class: "small muted"}, t("tl_after"))) : null,
      el("ul", {class: "clean toolrows"}, [...own].sort((a, b) => a.found - b.found).map(row)),
      el("details", {class: "about"}, el("summary", {}, t("tl_services")), el("ul", {class: "clean toolrows"}, tools.tools.filter(x => x.service).map(x => el("li", {}, el("span", {class: "mark"}, "·"), el("div", {class: "tl"}, el("b", {}, x.id), el("div", {class: "small muted"}, x.purpose))))))));
    const keys = el("details", {class: "card fold"}, el("summary", {}, t("s_keys")), el("p", {class: "muted small"}, t("s_keys_d")));
    for (const k of s.keys) {
      const input = el("input", {type: k.secret ? "password" : "text", placeholder: k.set ? k.shown : "", autocomplete: "off"});
      keys.append(el("div", {class: "field"}, el("label", {}, k.key, k.set ? el("span", {class: "chip ok", style: "margin-left:8px"}, "✓") : null),
        el("div", {class: "pick"}, input, el("button", {class: "btn", on: async () => { await api("/api/settings", {key: k.key, value: input.value}); toast(t("saved"), "ok"); show(); }}, t("save"))),
        el("span", {class: "hint"}, k.what, k.from_env ? ` (env ${k.env})` : "")));
    }
    v.append(keys);
    v.append(el("div", {class: "grid2"},
      el("div", {class: "card"}, el("h2", {}, t("s_shortcut")), el("p", {class: "muted small"}, t("s_shortcut_d")),
        el("button", {class: "btn", on: async () => { const r = await api("/api/shortcut", {}); toast("✓ " + r.path, "ok"); }}, t("make_shortcut"))),
      el("div", {class: "card"}, el("h2", {}, t("s_about")), el("div", {class: "small"}, el("b", {}, `Q1 Research Studio ${s.version}`), ` · Python ${s.python} · ${s.platform} `, copyBtn(`Q1 Research Studio ${s.version} · Python ${s.python} · ${s.platform}`)),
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
      blocked.append(el("pre", {class: "doc"}, d.bytes[i]), el("div", {class: "row", style: "margin-top:8px"}, btn, copyBtn(d.bytes[i]), msg));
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
        out.replaceChildren(el("pre", {class: "doc", style: "margin-top:12px"}, r.bytes), el("div", {class: "row", style: "margin-top:8px"}, save, copyBtn(r.bytes), note));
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
        input = el("select", {"aria-label": L(f, "label")}, f.required ? null : el("option", {value: ""}, "—"), choices.map(c => el("option", {value: c}, f.type === "stage" ? stageTitle(c) : c)));
        input.style.width = "100%";
      } else if (f.type === "longtext") input = el("textarea", {rows: 3, "aria-label": L(f, "label"), style: "font-family:var(--font);font-size:14px"});
      else input = el("input", {type: "text", "aria-label": L(f, "label")});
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
  return el("details", {class: "card tool", "data-find": [a.id, a.label, a.label_bn, a.help, a.help_bn].join(" ").toLowerCase()}, el("summary", {}, el("span", {class: "ic"}, icon(human ? "lock" : (ic || "play"))),
    el("div", {}, el("div", {class: "tt"}, L(a, "label"), a.network ? el("span", {class: "tag-net"}, "🌐 " + t("network")) : null, a.careful ? el("span", {class: "tag-net"}, "⚠ " + t("careful")) : null),
      el("div", {class: "ds"}, L(a, "help")))), body);
}
/* A Markdown file as readable text inside the app: headings, lists, tables, bold and code. Text nodes only. */
function inlineText(text) {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/).filter(Boolean).map(x => x.startsWith("**") ? el("b", {}, x.slice(2, -2)) : x.startsWith("`") ? el("code", {}, x.slice(1, -1)) : x);
}
function readable(text) {
  const out = []; let list = null, table = null;
  for (const raw of text.replace(/<!--[\s\S]*?-->/g, "").split("\n")) {
    const line = raw.trim(), item = line.match(/^(?:[-*]|\d+[.)])\s+(.*)/), head = line.match(/^(#{1,6})\s+(.*)/);
    if (item) { if (!list) out.push(list = el("ul")); list.append(el("li", {}, inlineText(item[1]))); table = null; continue; }
    if (line.startsWith("|")) {
      if (!table) { table = el("table"); out.push(el("div", {class: "tablewrap"}, table)); }
      if (!/^[|:\s-]+$/.test(line)) table.append(el("tr", {}, line.replace(/^\||\|$/g, "").split("|").map(c => el("td", {}, inlineText(c.trim())))));
      list = null; continue;
    }
    if (!line) { table = null; continue; }
    if (list && /^\s/.test(raw)) { list.lastChild.append(" ", ...inlineText(line)); continue; }
    list = table = null;
    out.push(head ? el(head[1].length === 1 ? "h2" : "h3", {}, inlineText(head[2])) : el("p", {}, inlineText(line)));
  }
  return out.map(x => x.tagName === "UL" && x.children.length > 12 && [...x.children].every(li => li.textContent.includes("sha256")) ? el("details", {}, el("summary", {}, t("show_n", {n: x.children.length})), x) : x);
}
async function readDoc(rel) {
  try {
    const d = await api(`/api/doc?rel=${encodeURIComponent(rel)}`), box = document.getElementById("modalBox");
    if (!d.exists) { toast(`${rel}: ${t("missing")}`, "bad"); return; }
    box.classList.add("wide");
    await modal(done => [el("div", {class: "reader"}, readable(d.text)), el("div", {class: "row stick"},
      el("button", {class: "btn ghost", on: () => openRel(rel)}, t("other_app")), el("button", {class: "btn", on: e => copyText(d.text, e.currentTarget)}, t("copy_out")),
      el("button", {class: "btn primary", on: () => done()}, t("close")))]);
    box.classList.remove("wide");
  } catch (e) { problem(e); }
}
const openRel = (rel, reveal) => api("/api/open", {rel, reveal: !!reveal});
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
document.getElementById("refresh").addEventListener("click", () => refreshOverview(true).then(show).catch(problem));
document.getElementById("projectSwitch").addEventListener("click", () => go("projects"));
window.addEventListener("hashchange", () => {
  const p = location.hash.slice(1);
  if (!VIEWS[p] || p === S.page) return;
  S.page = p;
  window.scrollTo(0, 0);
  if (S.ready) { renderNav(); show(); }
});
window.addEventListener("focus", async () => {
  if (!document.getElementById("modal").hidden) return;
  if (!S.ready || !S.overview || !S.overview.project || !["home", "approvals"].includes(S.page)) return;
  const was = JSON.stringify(S.overview), before = decided();
  try { await refreshOverview(true); } catch (e) { return; }
  if (decided() !== before) await afterDecision(before); else if (JSON.stringify(S.overview) !== was) show();
});
document.getElementById("skip").addEventListener("click", () => document.getElementById("view").focus());
(async () => {
  document.getElementById("view").replaceChildren(el("div", {class: "empty"}, el("div", {class: "spin", style: "margin:0 auto 10px"}), t("loading_project")));
  try {
    await loadBase();
    S.ready = true;
    const p = location.hash.slice(1);
    S.page = VIEWS[p] ? p : (S.overview.project ? "home" : "projects");
    renderNav(); show();
    const job = (await api("/api/jobs")).jobs.find(j => j.running);  // a reload must not lose a running job
    if (job) openDrawer(job, {quiet: true});
  } catch (e) { document.getElementById("view").replaceChildren(errorCard(e)); }
})();
