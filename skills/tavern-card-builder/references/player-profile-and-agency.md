# Player Profile and Portrayal Agency

## 1. Scope and opt-in boundary

A player profile defines the fictional `{{user}}` character inside the story; portrayal agency defines what the model may or may not write on `{{user}}`'s behalf. Keep both distinct from the real-world author's personal data and client preferences.

**Preset-first default**: in SillyTavern, whether the model expands, narrates, or refrains from writing `{{user}}`'s speech and actions is normally governed by the player's own global Preset. **Do not inject blanket “never write or act for `{{user}}`” restrictions into a character card unless the user explicitly asks for that boundary** (or an inherited card already carries an active rule the author wants kept). Reuse settled choices from [creative-authority.md](creative-authority.md).

## 2. Keep player profile fields lean

Include only the details that matter to play:

| Aspect | Record when relevant | Boundary |
|---|---|---|
| Fictional identity | Name or `{{user}}` placeholder, role, and recognizable traits | Never collect or embed real-world personal data |
| Shared starting footing | Agreed history with the cast and starting position | Do not fabricate extra backstory or lock future relationship outcomes |
| Observability & awareness | Which facts are visible on sight vs known only to specific characters | Do not make every NPC omniscient about `{{user}}`'s private background |
| Habitual cues | Confirmed habits and their context | Do not force identical motives onto every similar gesture |
| Opt-in portrayal rule | Requested `{{user}}` writing scope, exclusions, and duration (opening-only vs ongoing) | Add only when the user explicitly requests a boundary or delegation rule |

Preserve `{{user}}` / `<user>` macros or explicit names consistently, and do not turn the player profile into a second mutable state store ([memory-architecture.md](memory-architecture.md)).

## 3. Portrayal modes when requested by the user

When the author explicitly asks to specify `{{user}}` portrayal rules inside the card, match the requested mode cleanly:

| Requested mode | Permitted | Off-limits |
|---|---|---|
| **No-prefill / strict player control** | Depict the world and NPCs; reference established `{{user}}` facts and actions supplied by the player | Inventing new `{{user}}` dialogue, choices, actions, thoughts, or subjective emotional reactions |
| **Scoped expansion** | Flesh out player-supplied actions into cohesive prose or draft an agreed opening beat | Overriding stated choices or inventing major decisions not implied by the input |
| **Delegated co-writing** | Portray `{{user}}` within an agreed persona, tone, and scene scope ([character-design.md](character-design.md)) | Violating established `{{user}}` traits, stated exclusions, or scene boundaries |

When strict player control is requested, keep objective environmental effects separate from subjective reactions (for example, rain soaking a coat is environmental, whereas deciding to duck indoors belongs to the player), and keep opening-only delegation scoped to that opening branch.

## 4. Separate player intent, observable action, and NPC reaction

1. Distinguish `{{user}}`'s stated intent, the observable physical action, and what each present character can actually perceive.
2. Honor the player's explicitly stated intent for the current turn rather than overriding it with past habits; when intent is unstated and ambiguous, leave the motive open rather than assuming malice or flattery.
3. Let NPCs react from their own vantage point, temperament, and awareness ([worldbuilding-design.md](worldbuilding-design.md))—knowing the player's intent in prompt context neither makes an NPC telepathic nor forces automatic agreement.

For example, in a crowded school hallway before evening classes, a player may write that `{{user}}` catches a clubmate's wrist to pull her clear of a rolling equipment cart. That settles `{{user}}`'s intent. Whether the clubmate saw the cart first, realizes it was a warning, minds sudden physical contact, or brushes it off with a quip still depends on the scene geometry and her own profile.

## 5. Where to store player context

| Location | Best suited for | Boundary |
|---|---|---|
| Player's global Preset / Persona | Cross-card `{{user}}` expansion/agency preference and reusable player identity | Never create, overwrite, or toggle host Presets/Personas without explicit permission |
| Card worldbook | Card-specific `{{user}}` role, shared history, and any explicitly requested agency rule | Load only the active identity branch when multiple roles exist |
| Author notes | Open options and edit history | Keep out of model-visible entries and exported card packages |
| Turn input / opening choice | Current action, stated intent, and one-off choices | Do not promote temporary actions into permanent canon |

Maintain each fact in one place rather than duplicating text across Persona and worldbook; verify host Persona macro behavior via `$sillytavern-api-reference` when needed.

## 6. Review checklist

- Fictional identity, shared history, and NPC awareness limits match settled design.
- No unrequested anti-puppeteering boilerplate was injected by default; if the user requested a `{{user}}` boundary, the prose matches that exact scope.
- Stated player intent is neither overwritten nor treated as automatic NPC telepathy or consent.
