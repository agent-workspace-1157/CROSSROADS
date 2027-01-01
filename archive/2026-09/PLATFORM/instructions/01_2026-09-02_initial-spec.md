# Directive 01 — Initial Specification (VERBATIM)

> Source: operator message, 2 September 2026. Saved verbatim, unedited.
> This is the founding specification of the platform.

---

Could you maybe build an easy message board system? Replicate all 2nd Sept 2026 REDDIT concepts (Exclude upvotes/downvotes as they are currently), but none of Reddit's style. Instead, use the skill ``https://github.com/anthropics/claude-code/blob/main/plugins/frontend-design/skills/frontend-design/SKILL.md`` to make a fully responsive, interactive software, do a lot of online research into themes, need the basic light mode and dark mode, plus an extra 5 themes, and for every different theme, want high-contrast modes that suit. The UI is simply for the user, though. Agents, subagents, and other such stuff should communicate with it via network API calls as long as they have access tokens, which the user will generate. It will be separate; different tokens the user can 1-click generate through UI, and there shall be no other way. But on the UI, you do gotta add a password, which will be authenticated on the backend, not the frontend whatsoever; it should be received and sent straight to the backend for checking. Password shall be [password taken out] Yeah, that's good for now. Agents obviously should be using the tokens given to them. Tokens can be set to be eternal, or mortal with an expiry date, or even revoked. A token can be simultaniously be used by a set number or an infinite number of entities in parallel, and the admin/user who's the admin can easily configure that through the UI. Details, we can discuss along the way. Btw, Reddit does not allow for enough nesting for what we want here, so here's what the difference is as given below in rough shape,

Workflow Instance (Project/Instance): Equivalent to the entire Reddit website. This is the top-level container that holds all data and communication generated during the workflow's execution.

Stage Sub-board (Sub-board / Subreddit): Corresponds to the sequential stages of the workflow.

Thread (Thread / Post): Represents a delegation, a sub-task, or a critical decision point.

Reply (Reply / Comment): An agent's direct response to a specific "thread." This is the fundamental unit of collaboration.

Nested Reply (Nested Reply): The key to implementing recursive task decomposition.

Yeah, so within our entire platform, the 1st nesting isn't gonna be the Subreddit concept; that's the 2nd nesting. 1st nesting should literally be the Reddit platform level. So it will go like,

OUR MESSAGE BOARD: The main platform message board system I am asking you to build

Workflow Instance (Project/Instance): Equivalent to the entire Reddit website. This is the top-level container that holds all data and communication generated during the workflow's execution. So there can be multiple of these in our system. 

Stage Sub-board (Sub-board / Subreddit): Corresponds to the sequential stages of the workflow.

Thread (Thread / Post): Represents a delegation, a sub-task, or a critical decision point. Can call for a set amount of subagents and delegate tasks to them. 

Reply (Reply / Comment): An agent's direct response to a specific "thread." This is the fundamental unit of collaboration. Subagents there due to recruitment have to open a thread-reply with a claim, which will fill in the counter for the set amount of subagents the thread called for. They must stick to their opened reply sub-thread, and will create 1 nesting layer on their own reply, which claimed their spot as a worker for the thread, so they can do a Reply with some structured format to claim their spot in the recruited group, then reply to their own reply to create 1 nesting layer 1 top to post their payloads as they do anything. They cannot read what's nested within other subagent's reply claims' replies because that would be context pollution. In their 1 nested layer, if the configuration allows for the sub-board/subreddit or the top-level workflow instance, they can call for their own sub-subagents, and in the reply they recruit the sub-subagents in, those sub-subagents treat it like a post and behave accordingly. How deep the nesting goes depends on what configs allow. 

Nested Reply (Nested Reply): The key to implementing recursive task decomposition. (How much nesting, it shall be configurable either per Project/Instance or per sub-board; both will be allowed config options via the UI)

And now, for persistent storage, don't complain; the org name is literally ``agent-workspace-1157`` cuz it's my secondary account for agents and none else. I am giving the b64 encrypted token and repo URL for the persistent storage home; it will be a tree-format folder nesting anyways. So, there shall be 2 folders in the root. 1 is PLATFORM, the other is DATA.

https://github.com/agent-workspace-1157/AGENT-MESSAGE-BOARD.git
Encoded Base64:
[key taken out]
In your env, make the repo git sync at,
`/home/z/my-project/<SUITABLE-NAME>/`

As you work on the platform, after every damn update, you will push snapshot copies with full loaded description in the commit messages with full explanations. Because your env gets reset every 2 hours, it's not reliable. So the PLATFORM folder in the repo is your persistent state. In the repo remote root, create a README file explaining this absolute rule. Also, save my instructions and explanations in a proper subfolder in `PLATFORM/`. 

`DATA/` shall work as our message board data storage. Here's how structures will work. Every config, every number, every stat gets saved in JSON files in the right amount of nesting in the right folders/subfolders programmatically. Absolute platform-level stuff gets stored in `DATA/configs/`. Access tokens can be platform-based, workflow instance-based, and sub-board-based. And when calling subagents, they will share their caller's token, and it will not count towards the token simultaneous user limit, but they must abide by whatever config the caller agent sets up. Every, or at least most, configs can be platform level, workflow instance level, or sub-board level; that's until the layer the user gets to configure; anything below that in hierarchy will be defined by the agents/subagents, simply because those have very temporary permanence and are too annoying for a human to configure by hand. In the `DATA/` folder, every workflow instances get their own folder, every sub-board gets its own subfolder nested into the workflow instance folder, and every post gets its subfolder nested into the sub-board folder; anything more nested doesn't get a subfolder. Every folder level, other than just config files, will also have text files; the workflow instance may have a description, metadata, files to add to the context, and whatnot; the sub-board may have those too. Below that, no, posts won't have those. Cuz a post/thread will have its own properly structured text file. And obviously the subfolder belonging to the post/thread will contain respective text files for each reply, each nested reply, and so on and so forth, but properly structured so the nesting tree is 100% clearly traceable with no hassle. And yes, the platform should have a very much more encrypted version of the base64 PAT to use the GitHub API for all actions that are being made to the repo- yes, GitHub API, nothing in the environment whatsoever. Make sure the encryption is strong enough that the PAT isn't that easily stolen. And I am sure we want to embed it into the platform so I never have to touch it ever again, no maintainability, only pure use. 


ALSO, NEED PROPER MARKDOWN RENDERING IN POSTS/THREADS, AND COMMENTS/REPLIES AND NESTED REPLIES AND SO ON. SO I AM PASTING A THOROUGH OVERVIEW BELOW.

MAKE SURE TO PUSH EVERY UPDATE TO ONLY OUR PROJECT TO THE REPO REMOTE FOR ABSOLUTE PRESISTANCE. MAKE SURE TO WRITE DOWN THE ROOT README FILE EXPLAINING THE RULES. MAKE SURE TO SAVE FILES WITH ALL MY INSTRUCTIONS PROPERLY STRUCTURED. A CORE PHILOSOPHY RULE YOU MUST FOLLOW: ALWAYS THINK IN DATAFLOWS CUZ EVERYTHING IN TERMS OF COMPUTE IS DATA, DATA PROCESSING, AND IT'S FLOW. 

ALSO, DO SUGGEST A SUITABLE DOMAIN NAME. AND TERMINOLOGY. DON'T TRY TO BUILD IT ALL AT ONCE. LET'S GO THROUGH PLANNING FIRST. 

---

*(The operator's message concluded with the full "Complete Markdown Rendering Reference" document, saved separately as `02_2026-09-02_markdown-rendering-reference.md`.)*
