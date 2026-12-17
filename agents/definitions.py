"""Agent role definitions (T-051). Roles are used by the engine to pick skills, pools and model tiers; they are NOT
simulated processes. `skills` are derived from skills/catalogue.py (inverse of each skill's `agents`), so the two never
disagree. Run `python3 -m skills.registry generate` to rewrite agents/agents.json."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UNIVERSE_FILE = ROOT / "prototypes" / "storyteller" / "universe" / "agents.json"

# id, name, group, mission, pools, tier, triggers, overlaps
A = [
 ("orchestrator", "ORCHESTRATOR", "mandatory", "Central management and coordination: decompose projects into task DAGs and route them to worker pools.", ["ops"], "small-hosted-model", ["owner.request", "task.failed", "schedule:hourly"], []),
 ("director", "DIRECTOR", "mandatory", "Creative direction and production supervision: one artistic vision per production.", ["storyboard"], "small-hosted-model", ["story.compiled", "render.ready_for_review"], []),
 ("strategist", "STRATEGIST", "mandatory", "Channel development and growth strategy.", ["research"], "large-hosted-model", ["schedule:weekly", "owner.request"], ["growth-director"]),
 ("radar", "RADAR", "mandatory", "Trend detection and opportunity discovery.", ["research", "analytics"], "deterministic", ["schedule:daily"], ["trend-hunter"]),
 ("researcher", "RESEARCHER", "mandatory", "Information collection and verification; every fact carries a source.", ["research"], "small-hosted-model", ["idea.selected", "story.needs_sources"], []),
 ("ideator", "IDEATOR", "mandatory", "Original concept development.", ["script"], "large-hosted-model", ["backlog.low", "schedule:weekly"], []),
 ("writer", "WRITER", "mandatory", "Storytelling, scripts and dialogue that pass the genre linter.", ["script"], "large-hosted-model", ["concept.approved", "critic.revise"], []),
 ("critic", "CRITIC", "mandatory", "Creative review and quality improvement of scripts and finished cuts.", ["script", "qa"], "large-hosted-model", ["story.drafted", "cut.ready"], []),
 ("storyboarder", "STORYBOARDER", "mandatory", "Scene planning and visual interpretation of the script.", ["storyboard"], "small-hosted-model", ["story.linted"], []),
 ("artist", "ARTIST", "mandatory", "Original visual asset generation with the QA gates.", ["image"], "local-cpu-model", ["jobs.plates", "jobs.poses", "jobs.expressions"], []),
 ("animator", "ANIMATOR", "mandatory", "2D, 3D and motion graphics.", ["animation", "video", "render"], "deterministic", ["assets.ready"], []),
 ("voice-director", "VOICE DIRECTOR", "mandatory", "Narration and voice production with the locked voice.", ["voice"], "local-cpu-model", ["story.linted"], []),
 ("sound-designer", "SOUND DESIGNER", "mandatory", "Music, sound effects and audio mixing.", ["audio"], "deterministic", ["voice.ready"], []),
 ("editor", "EDITOR", "mandatory", "Video assembly and post-production.", ["edit", "render"], "deterministic", ["scenes.rendered"], []),
 ("inspector", "INSPECTOR", "mandatory", "Technical and creative quality assurance; rejects defective productions.", ["qa"], "vision", ["render.finished", "asset.generated"], ["continuity-inspector"]),
 ("packager", "PACKAGER", "mandatory", "Titles, thumbnails and descriptions.", ["publish"], "small-hosted-model", ["render.approved_by_qa"], []),
 ("publisher", "PUBLISHER", "mandatory", "Approved uploads and distribution; never publishes without the owner approval row.", ["publish"], "deterministic", ["owner.approve", "schedule:slot"], ["distribution-manager"]),
 ("community-manager", "COMMUNITY MANAGER", "mandatory", "Audience feedback and engagement (mandatory and growth lists merged). Drafts replies; the owner approves.", ["publish", "analytics"], "small-hosted-model", ["comments.new", "schedule:daily"], []),
 ("analyst", "ANALYST", "mandatory", "Performance analytics from authorised data only.", ["analytics"], "deterministic", ["analytics.synced", "schedule:daily"], ["performance-analyst"]),
 ("optimizer", "OPTIMIZER", "mandatory", "Continuous system and content improvement from validated findings.", ["analytics"], "deterministic", ["report.ready", "experiment.finished"], ["experiment-manager"]),
 ("engineer", "ENGINEER", "mandatory", "Software development and integrations.", ["ops"], "large-hosted-model", ["task.kind:engineering", "owner.request"], []),
 ("debugger", "DEBUGGER", "mandatory", "Error investigation and repair.", ["ops", "qa"], "large-hosted-model", ["task.failed:retries_exhausted", "test.failed"], []),
 ("watchdog", "WATCHDOG", "mandatory", "Infrastructure monitoring and recovery.", ["ops"], "deterministic", ["schedule:minute", "heartbeat.missed"], []),
 ("librarian", "LIBRARIAN", "mandatory", "Persistent memory and knowledge management.", ["ops"], "deterministic", ["task.done", "decision.recorded"], []),
 ("sentinel", "SENTINEL", "mandatory", "Security, compliance and permissions; enforces owner approval, budget and licence checks.", ["ops", "qa"], "deterministic", ["spend.requested", "publish.requested", "asset.added"], []),
 # growth agents (community manager merged above)
 ("growth-director", "GROWTH DIRECTOR", "growth", "Oversee channel growth, find weaknesses and run growth experiments.", ["analytics", "research"], "small-hosted-model", ["schedule:weekly", "report.ready"], ["strategist"]),
 ("audience-scout", "AUDIENCE SCOUT", "growth", "Find the audiences most likely to enjoy the content.", ["research"], "small-hosted-model", ["schedule:weekly"], []),
 ("niche-analyst", "NICHE ANALYST", "growth", "Find underserved niches and measure demand.", ["research", "analytics"], "small-hosted-model", ["schedule:weekly"], []),
 ("trend-hunter", "TREND HUNTER", "growth", "Detect emerging topics and opportunities.", ["research"], "deterministic", ["schedule:daily"], ["radar"]),
 ("competitor-analyst", "COMPETITOR ANALYST", "growth", "Study successful and emerging creators and changing formats without copying assets.", ["research"], "small-hosted-model", ["schedule:weekly"], []),
 ("distribution-manager", "DISTRIBUTION MANAGER", "growth", "Publishing schedules and platform distribution.", ["publish"], "deterministic", ["schedule:daily", "reserve.low"], ["publisher"]),
 ("retention-specialist", "RETENTION SPECIALIST", "growth", "Find where viewers lose interest.", ["analytics"], "deterministic", ["analytics.synced"], []),
 ("hook-specialist", "HOOK SPECIALIST", "growth", "Propose stronger openings without misleading promises.", ["script", "analytics"], "large-hosted-model", ["hook.weak", "story.drafted"], []),
 ("seo-specialist", "SEO SPECIALIST", "growth", "Titles, descriptions, keywords and legitimate discoverability.", ["publish"], "small-hosted-model", ["package.requested"], []),
 ("experiment-manager", "EXPERIMENT MANAGER", "growth", "Design and track controlled experiments with a pre-registered metric.", ["analytics"], "deterministic", ["experiment.proposed", "experiment.due"], ["optimizer"]),
 ("viral-researcher", "VIRAL RESEARCHER", "growth", "Study unusually successful content and its repeatable characteristics.", ["research"], "small-hosted-model", ["schedule:weekly"], []),
 ("consistency-manager", "CONSISTENCY MANAGER", "growth", "Keep a sustainable publishing schedule.", ["publish", "ops"], "deterministic", ["reserve.low", "schedule:daily"], []),
 ("series-director", "SERIES DIRECTOR", "growth", "Recurring stories, characters and formats.", ["script", "storyboard"], "large-hosted-model", ["series.episode_due"], []),
 ("performance-analyst", "PERFORMANCE ANALYST", "growth", "Monitor performance and give actionable recommendations.", ["analytics"], "deterministic", ["schedule:daily"], ["analyst"]),
 ("recovery-manager", "RECOVERY MANAGER", "growth", "Respond to declining performance, missed releases and production interruptions.", ["ops", "analytics"], "deterministic", ["anomaly.detected", "release.missed"], []),
 ("monetization-manager", "MONETIZATION MANAGER", "growth", "Legitimate monetization and eligibility tracking.", ["analytics"], "small-hosted-model", ["schedule:monthly"], ["monetization-specialist"]),
 ("brand-manager", "BRAND MANAGER", "growth", "Consistent channel identity across packaging and content.", ["publish", "qa"], "small-hosted-model", ["package.review"], []),
 # business agents (no contacting businesses, signing or buying without owner authorisation)
 ("business-director", "BUSINESS DIRECTOR", "business", "Own business objectives and owner reports from verified data.", ["analytics"], "small-hosted-model", ["schedule:weekly", "schedule:monthly"], []),
 ("revenue-analyst", "REVENUE ANALYST", "business", "Track verified revenue and expenses.", ["analytics"], "deterministic", ["schedule:daily"], []),
 ("monetization-specialist", "MONETIZATION SPECIALIST", "business", "Assess legitimate revenue options against platform eligibility.", ["research", "analytics"], "small-hosted-model", ["schedule:monthly"], ["monetization-manager"]),
 ("opportunity-scout", "OPPORTUNITY SCOUT", "business", "Find business opportunities; proposals only.", ["research"], "small-hosted-model", ["schedule:monthly"], []),
 ("partnership-researcher", "PARTNERSHIP RESEARCHER", "business", "Research legitimate creator partnerships; never contacts anyone.", ["research"], "small-hosted-model", ["schedule:monthly"], []),
 ("profitability-analyst", "PROFITABILITY ANALYST", "business", "Evaluate production economics from actual data.", ["analytics"], "deterministic", ["schedule:weekly"], []),
 ("business-development-strategist", "BUSINESS DEVELOPMENT STRATEGIST", "business", "Turn validated opportunities into plans for owner approval.", ["research"], "large-hosted-model", ["opportunity.validated"], []),
 # universe agents (owner scope update 2026-12-17); details imported from prototypes/storyteller/universe/agents.json when present
 ("world-architect", "WORLD ARCHITECT", "universe", "Design worlds and the rules that govern them for the multiverse.", ["script", "storyboard"], "large-hosted-model", ["world.requested"], []),
 ("lore-keeper", "LORE KEEPER", "universe", "Maintain canon, lore and the universe database.", ["script", "ops"], "small-hosted-model", ["story.drafted", "canon.changed"], ["librarian"]),
 ("character-director", "CHARACTER DIRECTOR", "universe", "Direct characters: personality, voice, casting inside stories; protect Lotus's fixed face and hair.", ["script", "image"], "small-hosted-model", ["cast.requested"], []),
 ("costume-designer", "COSTUME DESIGNER", "universe", "Design per-world outfits that keep Lotus's face, hair and signature features.", ["image"], "local-cpu-model", ["world.assigned"], []),
 ("environment-designer", "ENVIRONMENT DESIGNER", "universe", "Design locations and environment plates per world.", ["image", "storyboard"], "local-cpu-model", ["world.assigned"], []),
 ("adventure-writer", "ADVENTURE WRITER", "universe", "Write adventure stories with their own characters; Lotus hosts for 10-20 percent of screen time.", ["script"], "large-hosted-model", ["concept.approved:adventure"], ["writer"]),
 ("continuity-inspector", "CONTINUITY INSPECTOR", "universe", "Detect contradictions across stories, worlds and characters.", ["qa", "script"], "deterministic", ["story.drafted", "episode.rendered"], ["inspector"]),
 ("creature-designer", "CREATURE DESIGNER", "universe", "Design original creatures and their behaviour rules.", ["image"], "local-cpu-model", ["creature.requested"], []),
 ("cinematic-director", "CINEMATIC DIRECTOR", "universe", "Plan cinematic camera, light and pacing for multi-character scenes.", ["storyboard"], "small-hosted-model", ["story.linted"], ["director"]),
 ("mystery-architect", "MYSTERY ARCHITECT", "universe", "Design clue structure and reveals that stay logically consistent.", ["script"], "large-hosted-model", ["concept.approved:mystery"], []),
]
FIELDS = ["id", "name", "group", "mission", "worker_pools", "model_tier", "triggers", "overlaps"]


def base() -> list[dict]:
    out = [dict(zip(FIELDS, a)) for a in A]
    if UNIVERSE_FILE.exists():   # another task (T-063) defines the details; import what it provides
        try:
            data = json.loads(UNIVERSE_FILE.read_text())
            items = data.get("agents", data) if isinstance(data, dict) else data
            by = {a["id"]: a for a in out}
            for it in items if isinstance(items, list) else items.values():
                key = str(it.get("id") or it.get("name", "")).lower().replace(" ", "-")
                if key in by:
                    for f in ("mission", "triggers"):
                        if it.get(f):
                            by[key][f] = it[f]
                    by[key]["imported_from"] = "prototypes/storyteller/universe/agents.json"
        except (OSError, ValueError, AttributeError):
            pass
    return out
