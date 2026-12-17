"""FACTORY skill catalogue: the compact source of truth for the 270 owner-listed skills (T-051).

Edit THIS file, then run `python3 -m skills.registry generate` to rewrite skills/<department>/skills.json,
skills/routing.json, agents/agents.json and docs/inventory/*.md. Nothing in the JSON is hand-written.

Conventions (so 270 x 17 fields are not typed by hand):
  * DEPARTMENTS holds per-department defaults (agents, pool, tier, phase, tools, inputs, outputs ...).
  * SKILL_TABLE is the owner's exact list (id|name|description).
  * IMPL holds per-skill facts: what real code or data exists today (`impl`), how much of the skill it covers
    (`scope` = partial | full), named tests, evidence (documents, measurements), proof of real use,
    the task that will deliver it (`plan`) and `landed` globs that flip the skill from "planned" to
    "partial or better" the moment a matching file appears.
  * Status is NEVER written here. skills/registry.py computes it from the files on disk.
"""
from __future__ import annotations
import re

SKILL_TABLE = """
# 1|channel-strategy|Channel Strategy
001|Channel Architecture|Design complete channel identities, target audiences and long-term strategies.
002|Niche Discovery|Identify underserved content markets.
003|Niche Validation|Evaluate demand, competition and sustainability.
004|Audience Segmentation|Identify different viewer demographics and interests.
005|Audience Psychology|Understand viewer attention, curiosity and motivations.
006|Channel Positioning|Differentiate channels from competing creators.
007|Brand Identity|Establish consistent visual identities and branding.
008|Channel Launch Planning|Develop structured channel launch strategies.
009|Content Pillars|Establish recurring categories of content.
010|Editorial Strategy|Prioritize content based on evidence and relevance.
011|Content Calendar|Organize production and publishing schedules.
012|Multi-Channel Management|Manage independent channels and their identities.
013|Cross-Platform Adaptation|Adapt content for YouTube, TikTok and other platforms.
014|Channel Lifecycle Management|Manage launch, growth, maturity and revitalization.
015|Monetization Planning|Identify legitimate revenue opportunities.
016|Market Differentiation|Discover unique content formats and positioning.
017|Channel Health Assessment|Detect declining performance and investigate causes.
018|Strategic Planning|Convert long-term goals into measurable objectives.
# 2|research|Research And Trend Intelligence
019|Web Research|Collect information from reliable online sources.
020|Trend Detection|Discover emerging topics and formats.
021|YouTube Trend Analysis|Analyze publicly accessible video performance and trends.
022|TikTok Trend Analysis|Identify emerging storytelling formats and topics.
023|Search Demand Analysis|Identify frequently searched subjects.
024|Competitor Intelligence|Analyze competitors without copying their creative assets.
025|Viral Pattern Analysis|Identify common characteristics of successful videos.
026|Trend Lifecycle Tracking|Detect emerging, peaking and declining trends.
027|Reddit Research|Discover interesting discussions and audience interests.
028|Social Media Listening|Monitor relevant public conversations.
029|News Monitoring|Discover timely stories from reliable sources.
030|Historical Research|Research historical subjects and their context.
031|Scientific Research|Interpret scientific information accurately.
032|Fact-Checking|Verify claims before production.
033|Source Verification|Assess source credibility and reliability.
034|Research Synthesis|Combine research into understandable production briefs.
035|Topic Saturation Analysis|Identify overcrowded and repetitive content categories.
036|Opportunity Scoring|Rank potential topics using transparent criteria.
# 3|ideation|Creative Ideation
037|Original Concept Generation|Develop completely original video ideas.
038|Brainstorming|Generate multiple creative directions.
039|High-Concept Development|Create immediately understandable, compelling premises.
040|What-If Scenarios|Develop creative hypothetical situations.
041|Story Premise Creation|Establish settings, characters and conflicts.
042|Series Creation|Build recurring episodic content.
043|Franchise Development|Create interconnected original characters and worlds.
044|Format Invention|Develop distinctive video presentation styles.
045|Creative Constraint Solving|Produce high-quality content with limited resources.
046|Topic Combination|Combine unrelated ideas into original concepts.
047|Contemporary Relevance|Connect evergreen topics with current interests.
048|Evergreen Ideation|Generate content with lasting relevance.
049|Seasonal Ideation|Develop timely seasonal content.
050|Emotional Concept Design|Develop concepts that inspire curiosity, suspense or wonder.
051|Concept Feasibility Scoring|Evaluate creative quality, complexity and production cost.
052|Originality Assessment|Detect excessive similarity to existing content.
053|Creative Variation|Generate meaningfully different interpretations of concepts.
054|Idea Backlog Management|Organize, categorize and prioritize unused ideas.
# 4|scriptwriting|Scriptwriting And Storytelling
055|Short-Form Scriptwriting|Write compelling scripts for vertical videos.
056|Long-Form Scriptwriting|Develop structured extended narratives.
057|Hook Writing|Capture viewer interest without misleading promises.
058|Narrative Structure|Develop coherent beginnings, developments and endings.
059|Story Pacing|Control how quickly information and events unfold.
060|Curiosity Gaps|Establish meaningful unanswered questions.
061|Plot Twist Development|Create surprising but logically consistent revelations.
062|Character Development|Create believable personalities, motivations and goals.
063|Dialogue Writing|Produce natural, distinctive dialogue.
064|Narration Writing|Optimize scripts for spoken delivery.
065|Emotional Writing|Communicate meaningful emotions through storytelling.
066|Suspense Building|Increase uncertainty and anticipation.
067|Conflict Development|Create compelling narrative obstacles.
068|Exposition Management|Communicate necessary information without boring viewers.
069|Script Compression|Remove unnecessary filler without losing meaning.
070|Ending Development|Create satisfying and memorable conclusions.
071|Script Rewriting|Improve weak scenes, dialogue and pacing.
072|Script Continuity Validation|Detect contradictions and unresolved story elements.
# 5|genres|Genre Specialization
073|Psychological Horror|Fictional stories driven by uncertainty and psychological tension.
074|Supernatural Horror|Original paranormal and unexplained stories.
075|Analog Horror|Original retro-media-inspired horror productions.
076|Cosmic Horror|Fictional unknown entities and existential mysteries.
077|Mystery|Clues, unanswered questions and coherent revelations.
078|Science Fiction|Speculative technological and futuristic stories.
079|Fantasy|Original worlds, mythology and characters.
080|Thriller|Fast-paced fictional narratives with escalating tension.
081|Adventure|Journeys, discoveries and obstacles.
082|Emotional Drama|Meaningful human-centered stories.
083|Comedy|Original humor and comedic timing.
084|Wholesome Storytelling|Positive, uplifting narratives.
085|Educational Content|Explain useful concepts through engaging presentations.
086|Documentary|Factual subjects with evidence and context.
087|Historical Storytelling|Explain historical subjects accurately.
088|Space Storytelling|Astronomy, fictional worlds and cosmic discoveries.
089|Nature Storytelling|Engaging wildlife and environmental stories.
090|Interactive Storytelling|Audience-driven choices, mysteries and episodic experiences.
# 6|directing|Directing And Storyboarding
091|Creative Direction|Establish an artistic vision for every production.
092|Visual Script Interpretation|Translate narration into meaningful visuals.
093|Storyboard Generation|Design sequential frames for every scene.
094|Shot List Creation|Define camera angles, shot durations and purposes.
095|Scene Blocking|Plan character locations and movements.
096|Camera Composition|Arrange visual elements professionally.
097|Camera Movement|Design pans, tilts, tracking shots and cinematic movement.
098|Visual Perspective|Select viewpoints that reinforce stories.
099|Lighting Direction|Establish mood through lighting.
100|Color Direction|Develop emotionally appropriate color palettes.
101|Environmental Direction|Design appropriate locations and surroundings.
102|Production Style Selection|Select the best visual medium for each story.
103|Scene Transition Planning|Connect scenes meaningfully.
104|Visual Pacing|Control visual changes and scene durations.
105|Reveal Timing|Coordinate important revelations with visual moments.
106|Continuity Supervision|Maintain consistency throughout productions.
107|Previsualization|Generate inexpensive previews before final rendering.
108|Directorial Review|Evaluate whether finished productions fulfill their creative vision.
# 7|art-generation|Art And Asset Generation
109|Image Generation|Generate original visual assets.
110|Image Prompt Engineering|Produce precise image generation instructions.
111|Video Prompt Engineering|Define camera movement, motion and visual continuity.
112|Character Design|Create original and recognizable characters.
113|Character Reference Sheets|Document character appearances from multiple angles.
114|Character Consistency|Preserve character identity across scenes.
115|Environment Design|Create detailed fictional and realistic environments.
116|Prop Design|Generate original objects and narrative assets.
117|Creature Design|Create distinctive fictional creatures.
118|Texture Generation|Produce materials and surface details.
119|Background Generation|Create visually coherent backgrounds.
120|Asset Segmentation|Separate characters and objects from backgrounds.
121|Image Compositing|Combine multiple visual layers.
122|Image Enhancement|Improve image quality and resolution.
123|Visual Artifact Detection|Identify malformed anatomy and generation errors.
124|Art Style Management|Maintain consistent original visual styles.
125|Asset Library Management|Organize reusable and approved assets.
126|Asset Provenance Tracking|Record asset origins, licenses and usage rights.
# 8|animation|Animation And Video Generation
127|Remotion Production|Build reusable programmatic video compositions.
128|FFmpeg|Implement reliable media processing and encoding.
129|Blender Automation|Develop procedural 3D scenes and automated rendering.
130|2D Animation|Animate illustrations, images and shapes.
131|3D Animation|Animate characters, environments and objects.
132|Motion Graphics|Develop professional animated graphics.
133|Kinetic Typography|Animate text in synchronization with narration.
134|Procedural Animation|Generate motion through reusable code.
135|Particle Systems|Produce smoke, dust, rain, sparks and atmospheric effects.
136|Parallax Animation|Create depth using multiple visual layers.
137|Camera Path Animation|Create controlled cinematic camera paths.
138|Character Rigging|Prepare characters for consistent movement.
139|Facial Animation|Generate appropriate character expressions.
140|Lip Synchronization|Synchronize mouth movements with speech.
141|AI Video Generation|Integrate authorized video generation services.
142|Physics Simulation|Generate believable environmental and object motion.
143|Visual Effects|Composite effects into scenes.
144|Rendering Optimization|Reduce rendering time and computational requirements.
# 9|audio|Voice And Audio Production
145|Text-to-Speech|Generate natural and clear narration.
146|Voice Casting|Select appropriate authorized voices.
147|Voice Consistency|Maintain the same narrator and character voices.
148|Emotional Voice Direction|Control emotional delivery.
149|Speech Pacing|Adjust speaking speed and pauses.
150|Pronunciation Management|Correct difficult pronunciations.
151|Multi-Character Dialogue|Produce distinct fictional character voices.
152|Narration Timing|Synchronize speech with visuals.
153|Atmospheric Sound Design|Develop immersive environments through sound.
154|Foley Production|Create sounds corresponding to visible actions.
155|Sound Effect Generation|Produce or source permitted sound effects.
156|Licensed Music Selection|Select music with verified usage rights.
157|Original Music Integration|Incorporate original or appropriately authorized music.
158|Audio Mixing|Balance narration, music and sound effects.
159|Audio Ducking|Lower background audio during narration.
160|Noise Reduction|Remove unwanted recording noise.
161|Loudness Normalization|Maintain consistent audio volume.
162|Audio Quality Inspection|Detect distortion, clipping and timing errors.
# 10|editing|Editing And Post-Production
163|Automated Video Editing|Assemble complete videos automatically.
164|Timeline Management|Coordinate scenes and media layers.
165|Cut Timing|Select effective editing points.
166|Jump-Cut Editing|Remove unnecessary delays.
167|Continuity Editing|Maintain spatial and narrative continuity.
168|Montage Creation|Combine related visual sequences.
169|Color Correction|Correct inconsistent exposure and colors.
170|Color Grading|Establish cinematic visual treatments.
171|Caption Generation|Generate accurate synchronized captions.
172|Caption Animation|Create readable animated captions.
173|Accessibility Optimization|Improve content readability and comprehension.
174|Safe-Zone Management|Account for platform interface overlays.
175|Aspect Ratio Conversion|Adapt videos to vertical and horizontal formats.
176|Resolution Management|Select appropriate video resolutions.
177|Video Compression|Optimize file size and visual quality.
178|Frame Inspection|Detect black frames, frozen frames and corruption.
179|Audio-Visual Synchronization|Detect and repair timing inconsistencies.
180|Final Production Inspection|Reject defective or unfinished productions.
# 11|packaging|Titles, Thumbnails And Packaging
181|Title Generation|Create accurate, engaging titles.
182|Title Variation|Generate alternative titles for testing.
183|Thumbnail Composition|Design professional thumbnail layouts.
184|Thumbnail Generation|Generate original thumbnails.
185|Thumbnail Focal-Point Optimization|Direct attention toward relevant subjects.
186|Thumbnail Readability|Verify mobile-sized readability.
187|Title-Thumbnail Alignment|Ensure consistent and accurate viewer expectations.
188|Description Writing|Develop useful and accurate descriptions.
189|Keyword Research|Discover relevant search terms.
190|Video SEO|Optimize legitimate discoverability.
191|Hashtag Selection|Select relevant and non-spammy hashtags.
192|Metadata Management|Maintain accurate video metadata.
193|Playlist Development|Organize related videos.
194|Series Labeling|Clearly identify related episodes.
195|Call-to-Action Placement|Encourage genuine viewer engagement.
196|Packaging Originality|Prevent repetitive and misleading packaging.
197|Brand Consistency|Maintain consistent channel identity.
198|Packaging Review|Inspect all metadata and visual packaging before publication.
# 12|publishing|Publishing And Community
199|YouTube API Integration|Implement authorized YouTube functionality using official documentation.
200|TikTok API Integration|Implement supported and authorized TikTok operations.
201|Account Authorization|Securely maintain account connections.
202|Upload Automation|Reliably upload completed videos.
203|Publishing Schedules|Manage content publishing calendars.
204|Publication Verification|Confirm actual publication status.
205|Failed-Upload Recovery|Recover failed uploads without duplicate publications.
206|Cross-Platform Repurposing|Adapt videos for different platforms.
207|Posting Frequency Optimization|Identify sustainable posting frequencies.
208|Community Monitoring|Collect accessible viewer feedback.
209|Comment Sentiment Analysis|Understand common audience reactions.
210|Comment Response Drafting|Prepare authentic community responses.
211|Community Post Creation|Produce relevant non-video posts.
212|Audience Question Collection|Discover audience-driven content ideas.
213|Collaboration Discovery|Identify legitimate creator partnerships.
214|Community Moderation|Identify spam, abuse and inappropriate interactions.
215|Reputation Management|Monitor quality and credibility concerns.
216|Platform Policy Compliance|Verify content and publishing against current platform requirements.
# 13|analytics|Analytics And Learning
217|YouTube Analytics Integration|Retrieve authorized channel statistics.
218|TikTok Analytics Integration|Retrieve authorized performance data.
219|Audience Retention Analysis|Identify viewer departure points.
220|Average Watch Duration Analysis|Measure viewing duration.
221|Completion Rate Analysis|Determine how often viewers finish videos.
222|Click-Through Rate Analysis|Analyze packaging performance where supported.
223|Engagement Analysis|Measure genuine likes, comments, shares and saves.
224|Subscriber Conversion Analysis|Identify videos attracting new followers.
225|Hook Performance Analysis|Evaluate the effectiveness of opening sequences.
226|Genre Performance Comparison|Compare storytelling genres.
227|Voice Performance Comparison|Compare narrator effectiveness.
228|Visual Style Comparison|Compare different production styles.
229|Video Length Optimization|Analyze suitable video durations.
230|A/B Experimentation|Test individual creative variables where supported.
231|Anomaly Detection|Identify unusual performance changes.
232|Performance Forecasting|Estimate possible future outcomes with uncertainty.
233|Production Cost Analysis|Compare production costs with results.
234|Continuous Improvement|Apply validated findings to future productions.
# 14|engineering|Software Engineering And Automation
235|Repository Architecture|Maintain a modular and scalable codebase.
236|GitHub Management|Manage commits, branches, issues and version history.
237|Skill Registry Management|Maintain a searchable inventory of all capabilities.
238|Dynamic Skill Loading|Activate relevant skills only when needed.
239|Agent Orchestration|Coordinate specialized agents.
240|Task Decomposition|Divide complex projects into executable tasks.
241|Production Queues|Manage pending, running, completed and failed jobs.
242|Dependency Management|Maintain compatible software dependencies.
243|Parallel Processing|Execute independent production tasks concurrently.
244|Cloud Deployment|Deploy FACTORY on approved infrastructure, prioritizing Oracle Cloud.
245|Docker Containerization|Develop reproducible execution environments.
246|Database Management|Maintain reliable production and analytics records.
247|Persistent Project Memory|Preserve decisions, results and previous experiences.
248|Checkpoint and Resume|Continue interrupted work.
249|API Integration Engineering|Connect and manage authorized external services.
250|Automated Testing|Validate software and production pipelines.
251|Mobile Dashboard Development|Enable complete management from an iPhone.
252|Watchdog and Recovery|Monitor services and automatically recover appropriate failures.
# 15|operations|Security, Reliability And Operations
253|Secret Management|Secure credentials, tokens and API keys.
254|Access Control|Restrict permissions to necessary functionality.
255|Security Auditing|Identify vulnerabilities.
256|Dependency Security Scanning|Detect compromised and insecure packages.
257|Backup Management|Create and verify recoverable backups.
258|Disaster Recovery|Restore FACTORY following operational failures.
259|Budget Enforcement|Prevent unauthorized spending.
260|API Cost Tracking|Monitor external service expenses.
261|Free-Tier Optimization|Maximize legitimate use of free resources.
262|Cloud Resource Monitoring|Monitor CPU, memory, storage and network consumption.
263|Storage Lifecycle Management|Safely organize, archive and clean obsolete assets.
264|Structured Logging|Produce searchable operational logs.
265|Incident Reporting|Document failures and corrective actions.
266|Copyright Compliance|Verify rights to all production assets.
267|Privacy Protection|Protect sensitive personal and account information.
268|Revenue Tracking|Track verified revenue and expenses.
269|Profitability Analysis|Evaluate production economics using actual data.
270|Autonomous Operational Governance|Enforce approval requirements, accountability and human oversight.
"""

DEPT_TITLES = {
    1: "Channel Strategy", 2: "Research and Trend Intelligence", 3: "Creative Ideation",
    4: "Scriptwriting and Storytelling", 5: "Genre Specialization", 6: "Directing and Storyboarding",
    7: "Art and Asset Generation", 8: "Animation and Video Generation", 9: "Voice and Audio Production",
    10: "Editing and Post-Production", 11: "Titles, Thumbnails and Packaging", 12: "Publishing and Community",
    13: "Analytics and Learning", 14: "Software Engineering and Automation", 15: "Security, Reliability and Operations",
}

POOLS = ["research", "script", "storyboard", "image", "video", "animation", "voice", "audio", "edit", "render",
         "qa", "publish", "analytics", "ops"]
TIERS = ["deterministic", "local-cpu-model", "small-hosted-model", "large-hosted-model", "vision"]
PHASES = {
    1: "Reliable production infrastructure",
    2: "Original storytelling and scriptwriting",
    3: "Professional visual production",
    4: "High-quality audio and editing",
    5: "Automated quality inspection",
    6: "Channel management and approved publishing",
    7: "Analytics and continuous improvement",
    8: "Multi-channel expansion",
}

# Creative direction (owner, 2026-12-17): Lotus is a traveling host and narrator, on screen 10-20 percent of each video;
# stories have their own characters; per-world outfits are allowed, face, hair and signature features stay fixed.
CREATIVE_NOTE = ("Lotus is a traveling host and narrator (10-20% of screen time); stories have their own characters; "
                 "per-world outfits allowed, face, hair and signature features fixed.")


def R(cpu=0.5, ram=0.5, gpu=False, heavy=False):
    return {"cpu": cpu, "ram_gb": ram, "gpu": gpu, "heavy_lock": heavy}


DEPARTMENTS = {
    1: dict(agents=["strategist"], pool="research", tier="small-hosted-model", phase=6,
            tools=["json", "docs"], inputs=["channel brief", "audience data (when available)"],
            outputs=["strategy document (JSON + markdown)"], perms=["writes_files"], res=R()),
    2: dict(agents=["researcher"], pool="research", tier="small-hosted-model", phase=2,
            tools=["http (authorised APIs or cited public pages only)", "sqlite"], inputs=["topic or query", "source list"],
            outputs=["cited findings (every fact carries a source URL)"], perms=["external_network", "writes_files"], res=R()),
    3: dict(agents=["ideator"], pool="script", tier="large-hosted-model", phase=2,
            tools=["json"], inputs=["channel brief", "genre module", "idea backlog"],
            outputs=["concept cards (JSON)"], perms=["writes_files"], res=R()),
    4: dict(agents=["writer", "critic"], pool="script", tier="large-hosted-model", phase=2,
            tools=["json", "story linter"], inputs=["concept card", "genre module", "canon and lore"],
            outputs=["story JSON that passes the linter"], perms=["writes_files"], res=R()),
    5: dict(agents=["writer", "ideator"], pool="script", tier="large-hosted-model", phase=2,
            tools=["genre module (JSON)", "story linter"], inputs=["genre module", "concept card"],
            outputs=["genre-conformant story JSON"], perms=["writes_files"], res=R()),
    6: dict(agents=["director", "storyboarder"], pool="storyboard", tier="small-hosted-model", phase=3,
            tools=["json", "story compiler"], inputs=["story JSON", "genre module"],
            outputs=["episode plan (shots, camera, light, transitions)"], perms=["writes_files"], res=R()),
    7: dict(agents=["artist"], pool="image", tier="local-cpu-model", phase=3,
            tools=["Stable Diffusion XL (local)", "WD14 tagger", "CCIP", "Pillow"], inputs=["image job (prompt, must-have tags)", "character canon"],
            outputs=["images + manifest with every score"], perms=["writes_files"], res=R(4, 8, False, True)),
    8: dict(agents=["animator"], pool="animation", tier="deterministic", phase=3,
            tools=["Remotion", "FFmpeg", "Node 22"], inputs=["episode plan", "image assets", "audio mix"],
            outputs=["rendered video or frames"], perms=["writes_files"], res=R(2, 3)),
    9: dict(agents=["voice-director", "sound-designer"], pool="audio", tier="local-cpu-model", phase=4,
            tools=["Kokoro-82M (local)", "FFmpeg", "whisper.cpp"], inputs=["narration text", "voice spec", "timeline"],
            outputs=["audio files (wav/mix) and timings"], perms=["writes_files"], res=R(1, 1.5)),
    10: dict(agents=["editor"], pool="edit", tier="deterministic", phase=4,
             tools=["FFmpeg", "Remotion"], inputs=["scenes", "audio mix", "captions"],
             outputs=["assembled video"], perms=["writes_files"], res=R(2, 2)),
    11: dict(agents=["packager"], pool="publish", tier="small-hosted-model", phase=6,
             tools=["json", "Pillow"], inputs=["finished video", "story tags", "series state"],
             outputs=["title, description, thumbnail and metadata record"], perms=["writes_files"], res=R()),
    12: dict(agents=["publisher", "community-manager"], pool="publish", tier="deterministic", phase=6,
             tools=["YouTube Data API (official)", "TikTok API (official)"], inputs=["approved video", "metadata", "owner approval row"],
             outputs=["upload state record"], perms=["needs_owner_approval", "publishes_public", "uses_account_credentials", "external_network"], res=R()),
    13: dict(agents=["analyst", "optimizer"], pool="analytics", tier="deterministic", phase=7,
             tools=["sqlite", "YouTube Analytics API (read-only)", "stdlib statistics"], inputs=["analytics store", "analytics tags per video"],
             outputs=["measured report; every number labelled with its source"], perms=["uses_account_credentials", "external_network"], res=R()),
    14: dict(agents=["engineer"], pool="ops", tier="deterministic", phase=1,
             tools=["Python 3.11+ stdlib", "sqlite3", "git"], inputs=["task definitions", "repository"],
             outputs=["code, configuration or task records"], perms=["writes_files"], res=R()),
    15: dict(agents=["sentinel", "watchdog"], pool="ops", tier="deterministic", phase=1,
             tools=["Python stdlib", "systemd (when deployed)"], inputs=["settings", "logs", "ledger"],
             outputs=["checks, ledgers, reports"], perms=["writes_files"], res=R()),
}

GENERIC_PROCEDURE = [
    "Check the emergency stop and the owner settings (budget, publishing approval) before starting.",
    "Gather the inputs listed for the skill; refuse to run on missing inputs.",
    "Run the {name} step with the cheapest tier that meets the quality standard (deterministic code first).",
    "Validate the output against the quality standard and write it with its source and a content hash.",
    "On failure follow the error handling; record the result so the engine can cache or resume it.",
]
GENERIC_QUALITY = [
    "Output is reproducible from its recorded inputs and parameters.",
    "No fabricated numbers: each figure is measured, verified or labelled unavailable.",
    "Only assets with a recorded licence are used.",
]
GENERIC_ERRORS = ["Fail closed: raise with the reason; never substitute invented data.",
                  "Retry transient failures with backoff (engine policy); stop on validation failure."]
GENERIC_RECOVERY = ["Re-run from the last cached task output (engine content-addressed cache).",
                    "Escalate to the owner dashboard after retries are exhausted."]
GENERIC_TESTS = ["Schema validation of the produced record."]

DEPT_QUALITY = {
    4: ["The story passes the genre linter (hook timing, act order, Lotus in the world in at least 25 percent of beats; to be revised for the 10-20 percent host role)."],
    5: ["The story passes the linter of its own genre module; genre rules, not generic ones."],
    7: ["Every image passes the QA gates (aesthetic, tag adherence, heads, hands, sharpness, identity) or is regenerated."],
    9: ["Narration uses only the locked voice (af_heart); output is loudness-checked."],
    12: ["Nothing is published unless the latest owner decision is approve AND public_publishing_approved is true."],
    13: ["Report states n, source and uncertainty; says 'no data' rather than estimating."],
    15: ["Fail safe: budget defaults to $0 and publishing to paused."],
}

# ---------------------------------------------------------------------------------------------------------------
AGENT_RULES = """
001-018: strategist
001-003,016: niche-analyst
004,005: audience-scout
006,007,197: brand-manager
008,011: consistency-manager
012-014,018: growth-director
015: monetization-manager
017: recovery-manager
019-036: researcher
020,021,022,023,026: radar,trend-hunter
024,025: competitor-analyst,viral-researcher
035,036,002,003: radar
037-054: ideator
042,043,194: series-director
052,071,072: critic
055-072: writer
057,181,182,225: hook-specialist
073-090: writer
091-108: director
093-105: storyboarder
106,108: inspector,critic
109-126: artist
123: inspector
125,126,237,238,247,263: librarian
127-144: animator
128,144,235,236,244,245,250,251,258: engineer
145-162: voice-director
153-162: sound-designer
162,178-180,185,186,198: inspector
163-180: editor
181-198: packager
189,190,191,192: seo-specialist
181,182,187,188: seo-specialist
193,194: series-director
195,196,197: brand-manager
199-207: publisher
203,206,207: distribution-manager
203,207: consistency-manager
208-215: community-manager
213: partnership-researcher,business-development-strategist
216,253-257,259-261,266,267,270: sentinel
217-234: analyst
219-221,225: retention-specialist
219-225: performance-analyst
230: experiment-manager,optimizer
231,244,252,257,258,262,264,265: watchdog
233,269: profitability-analyst
234: optimizer
239,240,241,243,248,270: orchestrator
250,252,264,265: debugger
015,268: monetization-specialist
015: opportunity-scout,business-development-strategist
268,269: business-director,revenue-analyst
042,043,072,101,106,112,113,114: world-architect
042,043,072: lore-keeper
112,113,114: character-director
112,113,114,116: costume-designer
101,115,119: environment-designer
081,090: adventure-writer
072,106: continuity-inspector
117: creature-designer
096-098,137: cinematic-director
077,060,061,090: mystery-architect
"""

TIER_RULES = """
001,002,003,006,016,018: large-hosted-model
004,005,008,009,010,012,013,014,015: small-hosted-model
007,011,017: deterministic
019,027,028,029,034: small-hosted-model
020,021,022,023,024,025,026,035,036: deterministic
030,031,032,033: large-hosted-model
037-044,046-050,053: large-hosted-model
045,051,054: deterministic
052: local-cpu-model
055-058,060-068,070,071: large-hosted-model
059,069,072: deterministic
073-090: large-hosted-model
091-105: small-hosted-model
106,107: deterministic
108: vision
109,112-119,122: local-cpu-model
110,111: small-hosted-model
120,123: vision
121,124,125,126: deterministic
127-138,142-144: deterministic
139,140: local-cpu-model
141: large-hosted-model
145-152: local-cpu-model
153-170: deterministic
171: local-cpu-model
172-177: deterministic
178-180: vision
181,182,187,188,189,190: small-hosted-model
183: deterministic
184: local-cpu-model
185,186,196,198: vision
191-195,197: deterministic
199-207: deterministic
208,210,211,212,213,215: small-hosted-model
209,214: local-cpu-model
216: small-hosted-model
217-270: deterministic
"""

PHASE_RULES = """
019,030-034: 2
020-029,035,036: 7
001-007,009,010,016: 6
008,011,015,017,018: 6
012,013,014: 8
042: 2
043: 8
106,108: 5
123,162,178-180,186,196,198,052,072,032,033: 5
127,128,144,107: 1
163,164,175,176,177: 4
181-198: 6
206,213: 8
217,218: 7
231,233,268,269: 7
244,251,252,253-270: 1
"""

RES_OVERRIDES = {
    109: R(4, 8, False, True), 110: R(0.2, 0.2), 112: R(4, 8, False, True), 113: R(4, 8, False, True),
    114: R(2, 4, False, True), 115: R(4, 8, False, True), 119: R(4, 8, False, True), 120: R(1, 2), 121: R(1, 1),
    123: R(4, 6, False, True), 139: R(4, 8, False, True), 141: R(0, 0, True, True),
    127: R(2, 3), 128: R(2, 1), 129: R(2, 3), 144: R(1, 1), 145: R(1, 1.5), 171: R(2, 1), 140: R(1, 1),
    163: R(2, 3), 178: R(1, 1), 180: R(1, 1), 184: R(4, 8, False, True), 185: R(2, 4, False, True), 186: R(1, 1),
    108: R(4, 6, False, True),
}
POOL_RULES = """
001-036: research
037-090: script
091-108: storyboard
109-126: image
120,121,123: qa
127-137,142-144: render
138-140: animation
141: video
145-152: voice
153-161: audio
162: qa
163-177: edit
178-180: qa
181-197: publish
186,198: qa
199-216: publish
217-234: analytics
235-270: ops
"""

PERM_RULES = """
141: spends_money,needs_owner_approval
199-205: needs_owner_approval,publishes_public,uses_account_credentials,external_network
206,210,211,213,215,156,259-261,270: needs_owner_approval
213: external_network
217,218: uses_account_credentials,external_network
244: needs_owner_approval,spends_money
"""
TIER_PERM = {"small-hosted-model": "spends_money", "large-hosted-model": "spends_money"}   # hosted tiers: budget is $0 until T-012

# ---------------------------------------------------------------------------------------------------------------
DEPS = """
002: 019,023
003: 002,035
006: 004,024
007: 006
008: 003,006,007
009: 006,004
010: 009,036
011: 010
012: 001
013: 175
014: 017
015: 003
017: 220
018: 010
020: 019
021: 019
022: 019
023: 019
024: 019
025: 021,024
026: 020
027: 019
028: 019
029: 019
030: 019,033
031: 019,033
032: 033
034: 032
035: 021
036: 003,035
037: 034
038: 037
039: 037
041: 037
042: 041
043: 042
046: 037
051: 037
052: 037
053: 037
054: 051
055: 041,058
056: 041,058
057: 055
058: 041
059: 058
060: 058
061: 058
063: 062
064: 055
065: 055
066: 058
067: 058
068: 055
069: 055
070: 058
071: 072
072: 055
073: 055
074: 055
075: 055
076: 055
077: 055
078: 055
079: 055
080: 055
081: 055
082: 055
083: 055
084: 055
085: 055,032
086: 055,032
087: 055,030
088: 055
089: 055
090: 055
092: 055
093: 092
094: 093
095: 093
096: 093
097: 094
098: 093
099: 092
100: 092
101: 092
103: 094
104: 094
105: 094
106: 093
107: 094
108: 107
110: 092,124
111: 110
112: 110
113: 112
114: 113
115: 110
116: 110
117: 110
118: 110
119: 115
120: 109
121: 120,119
122: 109
123: 109
125: 126
126: 109
127: 094
129: 127
130: 127
131: 129
132: 127
133: 127
134: 127
135: 127
136: 127
137: 127
138: 112
139: 138
140: 139,145
141: 111
142: 127
143: 127
144: 127
146: 145
147: 146
148: 145
149: 145
150: 145
151: 146
152: 145,171
154: 153
155: 153
157: 156
158: 145,155
159: 158
160: 145
161: 158
162: 161
163: 127,158
164: 163
165: 164
166: 165
167: 164
168: 164
169: 163
170: 169
171: 145
172: 171
173: 172
174: 172
175: 163
176: 163
177: 176
178: 163
179: 163
180: 178,179,162
182: 181
183: 181
184: 183
185: 184
186: 185
187: 184,181
188: 181
190: 189,188
191: 190
192: 188
193: 194
195: 188
196: 187
197: 196
198: 187,192,196
199: 201
200: 201
202: 199,198
203: 202
204: 202
205: 204
206: 175
207: 203
209: 208
210: 209
212: 208
214: 208
215: 209
216: 199
217: 201
218: 201
219: 217
220: 217
221: 217
222: 217
223: 217
224: 217
225: 219
226: 223
227: 223
228: 223
229: 221
230: 222
231: 217
232: 231
233: 260
234: 226,230
236: 235
237: 235
238: 237
239: 237
240: 239
241: 240
243: 241
244: 245
245: 242
248: 241
250: 235
251: 246
252: 262
254: 253
255: 254
256: 242
257: 246
258: 257
259: 260
260: 246
262: 264
263: 257
265: 264
266: 126
267: 253
268: 246
269: 268,233
270: 254,259
"""

TASK_KINDS = {
    "story.write": [55, 57, 58, 72],
    "story.compile": [72, 92, 93, 94, 110],
    "image.plate": [109, 119, 123],
    "image.pose": [109, 114, 123],
    "image.expression": [139, 114],
    "voice.narration": [145, 147],
    "audio.mix": [153, 155, 158, 159],
    "render.scene": [127, 128],
    "render.episode": [127, 163, 171, 172, 158],
    "qa.render": [178, 179, 180],
    "package.video": [181, 188, 192, 198],
    "publish.dry_run": [202, 203, 204, 205],
    "analytics.report": [217, 226, 234],
    "growth.plan": [226, 230, 234],
    "ops.health": [252, 262, 264],
    "ops.budget": [259, 260],
    "business.report": [268, 269, 233],
    "universe.world": [42, 43, 72, 101, 106],
    "animation.speech": [145, 140, 139, 138],
}

# ---------------------------------------------------------------------------------------------------------------
# Per-skill facts. Keys: impl ("py:module:symbol" | "file:path" | "glob:pattern" | None), scope, tests, ev, proof,
# plan (task id), landed (globs), note.
# ---------------------------------------------------------------------------------------------------------------
ST = "prototypes/storyteller"
SD = "prototypes/studio"
RL = "prototypes/remotion-lab"
AN = "prototypes/animation"
UV = "prototypes/storyteller/universe"
NOTE_IMG = "docs/research/2026-12-11-image-pipeline.md"
NOTE_LOTUS = "docs/research/2026-12-12-lotus-storyteller.md"
NOTE_STORY = "docs/research/2026-12-11-storytelling-engine.md"
NOTE_CHAR = "docs/research/2026-12-11-character-system.md"
NOTE_STYLES = "docs/research/2026-12-10-video-styles.md"
DEMO_FRAMES = "docs/research/assets/lotus-scifi-demo-frames.jpg"
METRICS = "docs/research/assets/2026-12-11-render-metrics.json"
T_ANALYTICS = [f"{ST}/tests/test_analytics.py"]
T_AUTH = [f"{ST}/tests/test_yt_auth.py"]
T_REG = ["tests/test_registry_*.py"]
T_ENGINE = ["tests/test_engine_*.py"]
T_RENDER = ["tests/test_render_*.py"]
T_GROWTH = ["tests/test_growth_*.py"]
T_OPS = ["tests/test_ops_*.py"]
T_BIZ = ["tests/test_business_*.py"]
T_ANIM = ["tests/test_animation_*.py"]
T_UNIV = ["tests/test_universe_*.py"]
L_LIPSYNC = [f"{AN}/lipsync/*.py", f"{AN}/lipsync/*.mjs"]
L_G2P = [f"{AN}/lipsync/g2p.py"]
L_NARR = [f"{AN}/lipsync/narrate.py"]
L_RIG = [f"{AN}/rig/*.py", f"{AN}/rig/*.mjs", f"{AN}/rig/*.tsx"]
L_NEURAL = [f"{AN}/neural/*.py"]
L_UNIV = [f"{UV}/*.py"]
L_WORLD = [f"{UV}/*world*.py", f"{UV}/*generator*.py"]
L_CONT = [f"{UV}/*continuity*.py", f"{UV}/*inspect*.py"]

IMPL = {
    7: dict(impl=f"file:{RL}/src/cast/brand.ts", scope="partial", ev=["CREATIVE-DIRECTION.md"], note="Brand palette and fonts exist; no channel-level identity system."),
    9: dict(impl=f"file:{ST}/genres", scope="partial", ev=["CREATIVE-DIRECTION.md", f"{ST}/README.md"], note="Nine genre modules act as content pillars."),
    11: dict(plan="T-054", landed=["pipelines/growth/*calendar*.py", "pipelines/growth/*schedul*.py"], scope="full", tests=T_GROWTH, note="Publishing calendar is part of T-054."),
    15: dict(plan="T-057", landed=["pipelines/business/*monet*.py", "pipelines/business/*report*.py"], scope="partial", note="Business layer reports eligibility from verified data only."),
    17: dict(plan="T-057", landed=["pipelines/business/*health*.py", "pipelines/business/*report*.py"], scope="partial"),
    18: dict(plan="T-057", landed=["pipelines/business/objectives.py", "pipelines/business/*milestone*.py"], scope="partial", tests=T_BIZ, note="Objectives and milestone registry (T-057)."),
    32: dict(impl=None, ev=["RESEARCH.md"], note="Verified/Reported/Assumption labelling is a documentation rule (AGENTS.md), not code."),
    42: dict(impl=f"file:{ST}/genres/series.json", scope="partial", plan="T-063", landed=L_UNIV, ev=[f"{ST}/lore/universe.json", NOTE_LOTUS], proof=[f"{ST}/build/series-embers-01/episode.json"], note="Series module and 3 'Embers' episodes; multiverse universe database is T-063."),
    43: dict(impl=f"file:{ST}/lore/universe.json", scope="partial", plan="T-063", landed=L_UNIV, ev=[NOTE_LOTUS], note="One universe (Lantern Archive); T-063 builds the multiverse database and world generator."),
    52: dict(impl="py:prototypes.studio.qa:assess", scope="partial", ev=[NOTE_IMG], note="Image-level check against known existing characters only; no story-level similarity check."),
    55: dict(impl=f"file:{ST}/stories", scope="partial", ev=[NOTE_LOTUS], proof=[f"{ST}/stories/scifi-01-tern.json"], note="Nine hand-authored (Claude session) stories exist; no automated writer until T-012."),
    57: dict(impl="py:prototypes.storyteller.compile:lint", scope="partial", ev=[NOTE_LOTUS], note="Hook TIMING is linted per genre; hook writing itself is manual."),
    58: dict(impl=f"file:{ST}/structures.json", scope="partial", ev=[NOTE_LOTUS], note="Nine act templates and an act-order linter."),
    59: dict(impl="py:prototypes.storyteller.compile:lint", scope="partial", ev=[NOTE_LOTUS], note="Pacing limits per genre are linted."),
    62: dict(impl=f"file:{ST}/canon/lotus.json", scope="partial", plan="T-063", landed=[f"{UV}/*character*.py", f"{UV}/*character*.json"], ev=["CREATIVE-DIRECTION.md", NOTE_LOTUS], note="One fully specified character (Lotus); story cast schema is T-063."),
    63: dict(plan="T-063", landed=[f"{UV}/*dialogue*.py", f"{UV}/*schema*.py", f"{UV}/*schema*.json"], scope="partial", note="Story schema v2 with cast and dialogue (T-063)."),
    72: dict(impl="py:prototypes.storyteller.compile:lint", scope="partial", plan="T-063", landed=L_CONT, ev=[NOTE_LOTUS, f"{ST}/lore/universe.json"], proof=[f"{ST}/build/scifi-01-tern/lint.json"], note="Lint plus lore continuity state today; continuity inspector is T-063."),
    73: dict(impl=f"file:{ST}/genres/horror.json", scope="partial", ev=[NOTE_LOTUS, f"{ST}/stories/horror-01-knocks.json"], proof=[f"{ST}/build/horror-01-knocks/episode.json"], note="Horror module and one demo ('Knocks'); psychological vs supernatural not separated."),
    74: dict(impl=f"file:{ST}/genres/horror.json", scope="partial", ev=[f"{ST}/stories/horror-01-knocks.json"], note="Shared with 073."),
    77: dict(impl=f"file:{ST}/genres/mystery.json", scope="partial", ev=[f"{ST}/stories/mystery-01-seat14.json"], proof=[f"{ST}/build/mystery-01-seat14/episode.json"], note="Module and one story; compiled, no render."),
    78: dict(impl=f"file:{ST}/genres/scifi.json", scope="partial", ev=[f"{ST}/stories/scifi-01-tern.json", NOTE_LOTUS], proof=[DEMO_FRAMES], note="Module and a rendered private demo."),
    79: dict(impl=f"file:{ST}/genres/dark-fantasy.json", scope="partial", ev=[f"{ST}/stories/fantasy-01-bell.json"], proof=[f"{ST}/build/fantasy-01-bell/episode.json"], note="Dark-fantasy module and one compiled story."),
    81: dict(impl=f"file:{ST}/genres/comedy-adventure.json", scope="partial", ev=[f"{ST}/stories/comedy-01-ghost-cafe.json"], note="Adventure is only the second half of the comedy-adventure module."),
    82: dict(impl=f"file:{ST}/genres/emotional.json", scope="partial", ev=[f"{ST}/stories/emotional-01-sunday.json"], proof=[f"{ST}/build/emotional-01-sunday/episode.json"], note="Module and one compiled story."),
    83: dict(impl=f"file:{ST}/genres/comedy-adventure.json", scope="partial", ev=[f"{ST}/stories/comedy-01-ghost-cafe.json", NOTE_LOTUS], proof=[f"{ST}/build/comedy-01-ghost-cafe/episode.json", f"{SD}/runs/demos/out-story-comedy-01-ghost-cafe-plates.json"], note="Module and a rendered private demo ('The Ghost Cafe')."),
    85: dict(impl=f"file:{RL}/src/styles/Quiz.tsx", scope="partial", ev=[NOTE_STYLES], note="Explainer styles (quiz, timeline, data race) are props, not an educational format."),
    87: dict(impl=f"file:{ST}/genres/myth-history.json", scope="partial", ev=[f"{ST}/stories/history-01-gears.json"], note="Module requires sources; one story."),
    92: dict(impl="py:prototypes.storyteller.compile:compile_story", scope="partial", ev=[NOTE_LOTUS], proof=[f"{ST}/build/scifi-01-tern/episode.json"], note="Story to image jobs and episode plan, rule-based."),
    93: dict(impl="py:prototypes.storyteller.compile:compile_story", scope="partial", ev=[NOTE_LOTUS], note="Beats become shots; no frame sketches."),
    94: dict(impl="py:prototypes.storyteller.compile:compile_story", scope="partial", ev=[NOTE_LOTUS], proof=[f"{ST}/build/scifi-01-tern/episode.json"], note="Shot list from beats with camera moves limited per genre."),
    97: dict(impl=f"file:{RL}/src/story/LotusEpisode.tsx", scope="partial", ev=[NOTE_LOTUS], note="Genre-allowed camera moves rendered in Remotion."),
    99: dict(impl=f"file:{RL}/src/story/light.tsx", scope="partial", plan="T-064", ev=[NOTE_STORY], note="Lighting engine with scene light capped at 12 percent over Lotus; animated city lighting is T-064."),
    100: dict(impl=f"file:{ST}/genres/horror.json", scope="partial", ev=[NOTE_LOTUS], note="Per-genre grade values."),
    101: dict(impl=f"file:{SD}/jobs/environments.json", scope="partial", plan="T-063", landed=L_WORLD, ev=[NOTE_IMG], note="Environment library per genre today; procedural world generator is T-063."),
    103: dict(impl=f"file:{RL}/src/story/LotusEpisode.tsx", scope="partial", ev=[NOTE_LOTUS], note="Genre transitions."),
    106: dict(impl="py:prototypes.studio.identity:check", scope="partial", plan="T-063", landed=L_CONT, ev=[NOTE_LOTUS, f"{SD}/calib/labels-v3.json"], note="Identity gates for Lotus only (19 of 29 good renders falsely rejected); per-world outfits now allowed, face and hair fixed."),
    107: dict(plan="T-053", landed=["pipelines/render/*profile*.py", "pipelines/render/*draft*.py"], scope="partial", note="Draft quality profile (T-053)."),
    109: dict(impl="py:prototypes.studio.gen:generate", scope="full", ev=[NOTE_IMG, f"{SD}/README.md"], proof=[f"{SD}/runs/scifi-01-tern/plates-manifest.json", f"{SD}/runs/lotus-manifest.json"], note="CPU SDXL generate-assess-regenerate loop; about 195-225 s per plate (measured). No tests."),
    110: dict(impl="py:prototypes.storyteller.compile:lotus_prompt", scope="partial", ev=[NOTE_LOTUS], note="Lotus prompt builder; 77-token overflow warning in gen.py."),
    112: dict(impl=f"file:{ST}/canon/lotus.json", scope="partial", plan="T-063", landed=[f"{UV}/*character*.py", f"{UV}/*outfit*.py", f"{UV}/*costume*.py"], ev=[f"{SD}/characters/lotus/bible.json", "CREATIVE-DIRECTION.md"], proof=[f"{SD}/characters/lotus/reference.png"], note="One approved character; outfit system and cast design are T-063."),
    113: dict(impl="py:prototypes.storyteller.model_sheet:job", scope="full", ev=[NOTE_LOTUS], proof=[f"{ST}/build/model-sheet/job-model-sheet.json"], note="16-view model sheet job (34 renders)."),
    114: dict(impl="py:prototypes.studio.identity:check", scope="partial", plan="T-063", landed=L_CONT, ev=[NOTE_LOTUS, f"{SD}/calib/labels-v3.json", f"{SD}/calib/gate-eval-v2.json"], note="Gates too strict (19 of 29 good renders rejected, 1 false pass); LoRA training awaits T-039."),
    115: dict(impl=f"file:{SD}/jobs/environments.json", scope="partial", ev=[NOTE_IMG], proof=[f"{SD}/runs/env-manifest.json"], note="Plates for each genre generated."),
    119: dict(impl="py:prototypes.studio.gen:generate", scope="full", ev=[NOTE_LOTUS], proof=[f"{SD}/runs/scifi-01-tern/plates-manifest.json"], note="Plates pass QA on the first pass in the sci-fi demo (6 of 6)."),
    120: dict(impl=f"file:{SD}/cutout.py", scope="partial", plan="T-060", landed=L_RIG, ev=[NOTE_LOTUS], note="Cut-out of Lotus from white; layered segmentation for the rig is T-060."),
    121: dict(impl=f"file:{RL}/src/story/LotusEpisode.tsx", scope="full", ev=[NOTE_LOTUS], proof=[DEMO_FRAMES], note="Lotus composited into generated plates; floor placement still open (T-048)."),
    123: dict(impl="py:prototypes.studio.qa:assess", scope="partial", ev=[NOTE_IMG, f"{SD}/vlm_judge.py", f"{SD}/calib/vlm-eval/judge-qwen3vl-2b.json"], note="Head count, hands, sharpness gates; CPU VLM judge is a T-044 feasibility run."),
    125: dict(impl=f"file:{SD}/runs/demos/out-story-lib-poses.json", scope="partial", ev=[NOTE_LOTUS], note="Shared pose library across three demos; no catalogue or search."),
    126: dict(impl="py:prototypes.studio.gen:generate", scope="partial", ev=["RESEARCH.md"], note="Manifests record model and licence per run; no per-asset licence database."),
    127: dict(impl=f"file:{RL}/src/story/LotusEpisode.tsx", scope="full", plan="T-053", landed=["pipelines/render/*scene*.py"], ev=[NOTE_LOTUS, "docs/research/assets/story-ep01-render-metrics.json"], proof=[DEMO_FRAMES, "docs/research/assets/story-ep01-render-metrics.json"], note="Three private demo episodes rendered (38-56 s each); T-053 adds scene-level rendering."),
    128: dict(impl=f"file:{RL}/scripts/lotus-build.mjs", scope="partial", plan="T-053", landed=["pipelines/render/ffm.py"], ev=[NOTE_STORY], note="FFmpeg used for mix and synthesis; no reusable wrapper yet."),
    130: dict(impl=f"file:{RL}/src/story/LotusEpisode.tsx", scope="partial", plan="T-060", landed=L_RIG, ev=[NOTE_LOTUS], note="Camera and parallax on stills; the layered 2D rig is T-060."),
    132: dict(impl=f"file:{RL}/src/styles/DataRace.tsx", scope="full", ev=[NOTE_STYLES], proof=[METRICS], note="Eleven style kits rendered and measured (2D 1.2-1.9 s per video second at concurrency 2)."),
    133: dict(impl=f"file:{RL}/src/styles/KineticType.tsx", scope="full", ev=[NOTE_STYLES], proof=[METRICS]),
    134: dict(impl=f"file:{RL}/src/styles/Generative.tsx", scope="partial", plan="T-059", landed=L_LIPSYNC, ev=[NOTE_STYLES], note="Generative art style; secondary motion (breathing, blinks) is T-059/T-060."),
    135: dict(impl=f"file:{RL}/src/story/LotusEpisode.tsx", scope="partial", ev=[NOTE_LOTUS], note="Atmosphere layers (rain, dust) behind Lotus only."),
    136: dict(impl=f"file:{RL}/src/styles/Parallax.tsx", scope="full", plan="T-064", ev=[NOTE_LOTUS], proof=[METRICS], note="Parallax style kit; layered city plates with light masks are T-064."),
    137: dict(impl=f"file:{RL}/src/story/LotusEpisode.tsx", scope="partial", plan="T-064", ev=[NOTE_LOTUS], note="Pan, push and drift; no free camera paths."),
    138: dict(impl=f"file:{RL}/src/mascots/rig.ts", scope="partial", plan="T-060", landed=L_RIG, ev=[NOTE_CHAR], note="Code-drawn rig for the superseded mascots (DEC-022); Lotus rig is T-060, neural puppet T-061."),
    139: dict(impl=f"file:{SD}/expressions.py", scope="full", plan="T-059", landed=L_LIPSYNC, ev=[NOTE_LOTUS], proof=[f"{SD}/runs/scifi-01-tern/expression-sheet.json"], note="Face-only inpainting, 8 of 8 expressions passed (140-153 s each, CPU); live expressions are T-059."),
    140: dict(impl=f"file:{RL}/src/mascots/Mouth.tsx", scope="partial", plan="T-059", landed=L_G2P, ev=[NOTE_CHAR], note="Rhubarb lip sync works on the old mascots; Lotus has no mouth animation yet (T-059)."),
    143: dict(impl=f"file:{RL}/src/story/LotusEpisode.tsx", scope="partial", plan="T-064", ev=[NOTE_LOTUS], note="Vignette, grain, bloom and lantern glow."),
    144: dict(impl=f"file:{RL}/scripts/bench.mjs", scope="partial", plan="T-053", landed=["pipelines/render/*bench*.py", "pipelines/render/*cache*.py"], ev=["docs/research/assets/2026-12-11-render-metrics-2cores-glim.json"], note="Render benchmarks exist; no optimisation layer yet."),
    145: dict(impl=f"file:{RL}/scripts/lotus-voices.mjs", scope="full", ev=[NOTE_LOTUS], proof=[f"{RL}/public/narration-fp32.wav"], note="Kokoro-82M fp32 locally: 14.7 s of speech in 2.9 s (measured)."),
    146: dict(impl=f"file:{RL}/scripts/lotus-voices.mjs", scope="partial", ev=[NOTE_LOTUS, "TASKS.md"], note="af_heart chosen by measurement (T-031); owner may veto."),
    147: dict(impl=f"file:{RL}/scripts/lotus-build.mjs", scope="full", ev=[NOTE_LOTUS], note="Build refuses any voice other than the canon voice."),
    148: dict(plan="T-059", landed=L_NARR, scope="partial", note="Emotional delivery per genre in the speech layer (T-059)."),
    149: dict(plan="T-059", landed=L_NARR, scope="partial", note="Pauses and speed by genre (T-059)."),
    150: dict(plan="T-059", landed=L_G2P, scope="partial"),
    151: dict(impl=f"file:{RL}/scripts/mascot-voices.mjs", scope="partial", plan="T-063", landed=[f"{UV}/*dialogue*.py"], ev=[NOTE_CHAR], note="Three mascot voices (superseded characters); story cast and dialogue are T-063."),
    152: dict(impl=f"file:{RL}/scripts/lotus-build.mjs", scope="partial", plan="T-059", landed=L_NARR, ev=[NOTE_LOTUS], note="Captions timed by characters per beat; phoneme timing is T-059."),
    153: dict(impl=f"file:{RL}/scripts/lib/genre-sfx.mjs", scope="full", ev=[NOTE_STORY], note="Genre beds synthesised by FFmpeg; no licences needed."),
    154: dict(impl=f"file:{RL}/scripts/lib/sfx.mjs", scope="partial", ev=[NOTE_STORY], note="Synthesised cues; no action-matched foley."),
    155: dict(impl=f"file:{RL}/scripts/lib/sfx.mjs", scope="full", ev=[NOTE_STORY], note="8 effects synthesised in 0.9 s (measured)."),
    158: dict(impl=f"file:{RL}/scripts/lotus-build.mjs", scope="full", ev=[NOTE_LOTUS], proof=[DEMO_FRAMES], note="Narration, bed and cues mixed in the three demos."),
    159: dict(impl=f"file:{RL}/scripts/lotus-build.mjs", scope="partial", ev=[NOTE_LOTUS], note="Bed ducks into silence before the twist; no continuous narration ducking."),
    161: dict(plan="T-053", landed=["pipelines/render/*loud*.py", "pipelines/render/*audio*.py", "pipelines/render/inspect*.py"], scope="partial", tests=T_RENDER, note="Loudness inspection (T-053)."),
    162: dict(plan="T-053", landed=["pipelines/render/*loud*.py", "pipelines/render/*audio*.py", "pipelines/render/inspect*.py"], scope="partial", tests=T_RENDER),
    163: dict(impl=f"file:{RL}/scripts/story-build.mjs", scope="partial", plan="T-053", landed=["pipelines/render/pipeline.py"], ev=[NOTE_LOTUS], note="Episode assembly works script-by-script; T-053 adds scene cache and concat."),
    164: dict(impl=f"file:{RL}/scripts/lotus-build.mjs", scope="partial", ev=[NOTE_LOTUS], note="Timeline JSON per episode."),
    170: dict(impl=f"file:{RL}/src/story/LotusEpisode.tsx", scope="partial", ev=[NOTE_LOTUS], note="Genre grade (saturation, tint, vignette, grain, bloom)."),
    171: dict(impl=f"file:{RL}/scripts/lib/words.mjs", scope="partial", ev=[NOTE_STYLES], note="whisper.cpp base.en word timing (2.8 s for 14.7 s, measured) in a script; episodes use character-timed chunks."),
    172: dict(impl=f"file:{RL}/src/styles/Audiogram.tsx", scope="partial", ev=[NOTE_LOTUS], note="Caption styles in Remotion."),
    176: dict(plan="T-053", landed=["pipelines/render/*profile*.py"], scope="partial", tests=T_RENDER, note="draft/standard/cinematic profiles (T-053)."),
    177: dict(plan="T-053", landed=["pipelines/render/ffm.py", "pipelines/render/pipeline.py"], scope="partial", tests=T_RENDER),
    178: dict(plan="T-053", landed=["pipelines/render/inspect*.py", "pipelines/render/*frame*.py"], scope="full", tests=T_RENDER, note="Frame inspection is an explicit T-053 deliverable."),
    179: dict(plan="T-053", landed=["pipelines/render/inspect*.py", "pipelines/render/*sync*.py"], scope="full", tests=T_RENDER, note="A/V sync inspection (T-053)."),
    180: dict(plan="T-053", landed=["pipelines/render/inspect*.py"], scope="partial", tests=T_RENDER, note="Final inspection combines frame, loudness and sync checks."),
    192: dict(plan="T-054", landed=["pipelines/growth/*metadata*.py", "pipelines/growth/*packag*.py"], scope="full", tests=T_GROWTH, note="Packaging and metadata checks (T-054)."),
    198: dict(plan="T-054", landed=["pipelines/growth/*packag*.py", "pipelines/growth/*metadata*.py"], scope="partial", tests=T_GROWTH),
    199: dict(impl="py:prototypes.storyteller.yt_auth:access_token", scope="partial", plan="T-054", landed=["integrations/*youtube*.py", "integrations/youtube/*.py"], tests=T_AUTH, ev=[NOTE_LOTUS], note="Read-only analytics sign-in exists; upload not built or approved."),
    200: dict(plan="T-054", landed=["integrations/*tiktok*.py", "integrations/tiktok/*.py"], scope="partial", note="TikTok route undecided (T-013)."),
    201: dict(impl="py:prototypes.storyteller.yt_auth:login", scope="partial", tests=T_AUTH, ev=[NOTE_LOTUS], note="PKCE sign-in, read-only scope, token 600 outside the repo; tested offline only."),
    202: dict(plan="T-054", landed=["pipelines/growth/*upload*.py"], scope="full", tests=T_GROWTH, note="Duplicate-safe upload state machine, dry run only (T-054)."),
    203: dict(plan="T-054", landed=["pipelines/growth/*calendar*.py", "pipelines/growth/*schedul*.py"], scope="full", tests=T_GROWTH),
    204: dict(plan="T-054", landed=["pipelines/growth/*upload*.py", "pipelines/growth/*verif*.py"], scope="partial", tests=T_GROWTH),
    205: dict(plan="T-054", landed=["pipelines/growth/*upload*.py"], scope="full", tests=T_GROWTH),
    207: dict(plan="T-054", landed=["pipelines/growth/*reserve*.py", "pipelines/growth/*calendar*.py"], scope="partial", tests=T_GROWTH, note="Content reserve levels (T-054)."),
    216: dict(plan="T-054", landed=["pipelines/growth/*polic*.py", "pipelines/growth/*packag*.py", "pipelines/growth/*metadata*.py"], scope="partial", tests=T_GROWTH, note="Checks behind the approval flags; no live policy reader (T-056 documents the sources)."),
    217: dict(impl="py:prototypes.storyteller.analytics:ingest_api", scope="partial", tests=T_ANALYTICS, ev=[NOTE_LOTUS], note="Reader written, never run against Google (no channel, T-046); CSV import is tested on synthetic data."),
    220: dict(impl="py:prototypes.storyteller.analytics:video_scores", scope="partial", tests=T_ANALYTICS, ev=[NOTE_LOTUS], note="Average view duration enters the per-video score; synthetic data only."),
    221: dict(impl="py:prototypes.storyteller.analytics:video_scores", scope="partial", tests=T_ANALYTICS, ev=[NOTE_LOTUS], note="Average percentage viewed is the main score input."),
    223: dict(impl="py:prototypes.storyteller.analytics:video_scores", scope="partial", tests=T_ANALYTICS, ev=[NOTE_LOTUS]),
    224: dict(impl="py:prototypes.storyteller.analytics:video_scores", scope="partial", tests=T_ANALYTICS, ev=[NOTE_LOTUS]),
    226: dict(impl="py:prototypes.storyteller.analytics:arms", scope="full", tests=T_ANALYTICS, ev=[NOTE_LOTUS], note="Bayesian per-genre estimates; code tested on synthetic data, no real audience data exists."),
    228: dict(impl="py:prototypes.storyteller.analytics:arms", scope="partial", tests=T_ANALYTICS, ev=[NOTE_LOTUS], note="Dimensions come from story tags; style comparison needs real data."),
    230: dict(plan="T-057", landed=["experiments/registry/*.py", "pipelines/business/*experiment*.py"], scope="full", tests=T_BIZ, note="Experiment registry (T-057); Mann-Whitney stats already in pipelines/business/stats.py."),
    233: dict(plan="T-057", landed=["pipelines/business/ledger.py", "pipelines/business/*report*.py"], scope="partial", tests=T_BIZ),
    234: dict(impl="py:prototypes.storyteller.analytics:plan", scope="partial", tests=T_ANALYTICS, ev=[NOTE_LOTUS], note="Thompson sampling with 30 percent exploration plans the next videos; applying it is manual."),
    235: dict(impl="py:pipelines.common:path", scope="partial", ev=["pipelines/CONTRACT.md", "ARCHITECTURE.md"], note="Shared module and contract; repository layout is by convention."),
    237: dict(impl="py:skills.registry:find", scope="full", tests=T_REG, ev=["docs/inventory/inventory.md"], note="This registry (T-051)."),
    238: dict(impl="py:skills.registry:load", scope="full", tests=T_REG, ev=["docs/inventory/inventory.md"], note="Lazy loader; find() imports nothing (tested)."),
    239: dict(plan="T-052", landed=["pipelines/engine/scheduler.py", "pipelines/engine/worker*.py", "pipelines/engine/__init__.py"], scope="partial", tests=T_ENGINE, note="Engine pools with leases and heartbeats."),
    240: dict(plan="T-052", landed=["pipelines/engine/production.py", "pipelines/engine/core.py"], scope="partial", tests=T_ENGINE, note="Persistent task DAG; whole-project decomposition stays with the Orchestrator agent (needs a model)."),
    241: dict(plan="T-052", landed=["pipelines/engine/db.py", "pipelines/engine/queue.py", "pipelines/engine/scheduler.py"], scope="full", tests=T_ENGINE, note="SQLite task table with states."),
    242: dict(impl=f"file:{SD}/requirements.txt", scope="partial", ev=[f"{RL}/package-lock.json"], note="Pinned versions in two prototypes; no unified dependency policy."),
    243: dict(plan="T-052", landed=["pipelines/engine/scheduler.py", "pipelines/engine/worker*.py", "pipelines/engine/resources.py"], scope="full", tests=T_ENGINE, note="Resource-aware worker pools."),
    244: dict(plan="T-055", landed=["infrastructure/*"], scope="partial", note="Oracle deploy kit, not deployed; signup awaits T-011."),
    246: dict(impl="py:pipelines.common:db", scope="full", ev=["pipelines/CONTRACT.md"], note="One SQLite WAL file with table prefixes per subsystem."),
    247: dict(plan="T-055", landed=["memory/*.py", "pipelines/ops/*memory*.py"], scope="full", tests=T_OPS, note="Persistent memory store (T-055)."),
    248: dict(plan="T-052", landed=["pipelines/engine/cache.py", "pipelines/engine/scheduler.py"], scope="full", tests=T_ENGINE, note="Content-addressed cache and leases: interrupted tasks resume."),
    249: dict(plan="T-054", landed=["integrations/*.py", "integrations/*/*.py"], scope="partial"),
    250: dict(impl=f"file:{ST}/tests/test_analytics.py", scope="partial", tests=T_ANALYTICS + T_AUTH, ev=["pipelines/CONTRACT.md"], note="Two prototype test scripts; the contract requires unittest tests per subsystem."),
    251: dict(plan="T-055", landed=["dashboard/*.py", "dashboard/*/*.py"], scope="full", tests=T_OPS, note="iPhone dashboard with owner controls (T-055)."),
    252: dict(plan="T-055", landed=["pipelines/ops/*watchdog*.py", "pipelines/ops/*health*.py"], scope="full", tests=T_OPS, note="Watchdog service and systemd units (T-055)."),
    253: dict(impl="py:pipelines.common:path", scope="partial", ev=["pipelines/CONTRACT.md", "AGENTS.md"], note="Convention: secrets in HOME/secrets mode 600; tested for the YouTube token only."),
    254: dict(impl="py:pipelines.common:update_settings", scope="partial", plan="T-055", landed=["pipelines/ops/controls.py", "pipelines/ops/approvals.py"], ev=["pipelines/CONTRACT.md"], note="Owner-only settings (publishing approval, budget) enforced by actor."),
    255: dict(plan="T-055", landed=["pipelines/ops/audit.py"], scope="partial", tests=T_OPS, note="Scheduled audits: secrets in tracked files, file modes, spend evidence (T-055)."),
    257: dict(plan="T-055", landed=["pipelines/ops/*backup*.py"], scope="full", tests=T_OPS),
    258: dict(plan="T-055", landed=["infrastructure/*restore*", "pipelines/ops/*restore*.py", "pipelines/ops/*backup*.py"], scope="partial", tests=T_OPS),
    259: dict(impl="py:pipelines.common:spend_allowed", scope="full", plan="T-055", landed=["pipelines/ops/spend.py"], ev=["pipelines/CONTRACT.md"], note="Hard $0 default budget gate; every paid call must ask first."),
    260: dict(plan="T-055", landed=["pipelines/ops/spend.py"], scope="full", tests=T_OPS, note="ops_spend ledger."),
    262: dict(impl="py:pipelines.engine.resources:ram_available_gb", scope="partial", plan="T-055", landed=["pipelines/ops/*resource*.py", "pipelines/ops/*health*.py"], tests=T_ENGINE, note="Engine reads CPU and RAM; no storage and network monitoring."),
    264: dict(impl="py:pipelines.common:log", scope="full", ev=["pipelines/CONTRACT.md"], note="JSON lines per component."),
    265: dict(plan="T-055", landed=["pipelines/ops/*incident*.py"], scope="partial", tests=T_OPS),
    268: dict(plan="T-057", landed=["pipelines/business/ledger.py"], scope="full", tests=T_BIZ, note="Revenue rows only when the owner entered them or an API returned them."),
    269: dict(plan="T-057", landed=["pipelines/business/*report*.py", "pipelines/business/ledger.py"], scope="partial", tests=T_BIZ),
    270: dict(impl="py:pipelines.common:stopped", scope="partial", plan="T-055", landed=["pipelines/ops/approvals.py", "pipelines/ops/controls.py"], tests=T_OPS, ev=["pipelines/CONTRACT.md", "AGENTS.md"], note="Emergency stop, owner-only settings, approval table contract."),
}


def expand(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-")
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def rules(text: str) -> list[tuple[list[int], list[str]]]:
    res = []
    for line in text.strip().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        k, v = line.split(":", 1)
        res.append((expand(k), [x.strip() for x in v.split(",") if x.strip()]))
    return res


def parse_table() -> tuple[dict[int, dict], list[dict]]:
    depts: dict[int, dict] = {}
    skills: list[dict] = []
    cur = None
    for line in SKILL_TABLE.strip().splitlines():
        if line.startswith("#"):
            n, folder, _ = line[1:].strip().split("|")
            cur = int(n)
            depts[cur] = {"number": cur, "folder": folder, "title": DEPT_TITLES[cur]}
        elif line.strip():
            sid, name, desc = line.split("|", 2)
            skills.append({"n": int(sid), "name": name, "description": desc, "dept": cur})
    return depts, skills


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def deps_map() -> dict[int, list[int]]:
    out: dict[int, list[int]] = {}
    for line in DEPS.strip().splitlines():
        k, v = line.split(":")
        out[int(k)] = [int(x) for x in v.split(",")]
    return out
