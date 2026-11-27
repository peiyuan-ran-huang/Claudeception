#!/bin/bash

# Claudeception Auto-Activation Hook
# This hook ensures the claudeception skill evaluates every interaction
# for extractable knowledge worth preserving.
#
# Installation:
#   1. Copy this script to ~/.claude/hooks/
#   2. Make it executable: chmod +x ~/.claude/hooks/claudeception-activator.sh
#   3. Add to ~/.claude/settings.json (see README for details)

cat << 'EOF'
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🧠 MANDATORY SKILL EVALUATION REQUIRED
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CRITICAL: After completing this user request, you MUST evaluate whether
it produced extractable knowledge using the claudeception skill.

EVALUATION PROTOCOL (NON-NEGOTIABLE):

1. COMPLETE the user's request first
2. EVALUATE: Ask yourself:
   - Did this require non-obvious investigation or debugging?
   - Was the solution something that would help in future similar situations?
   - Did I discover something not immediately obvious from documentation?

3. IF YES to any question above:
   ACTIVATE: Use Skill(claudeception) NOW to extract the knowledge

4. IF NO to all questions:
   SKIP: No skill extraction needed

5. IF Skill(claudeception) cannot be loaded:
   SAY SO with the reason, then use the fallbacks in the skill's
   resources/tentative-knowledge.md (section "Tier-3 offer wording, gates
   and fallbacks"): record a tentative note by hand from
   resources/instinct-template.yaml, and promote nothing without consent.
   If those files cannot be read either, say so and record nothing.

This is NOT optional. Failing to evaluate means valuable knowledge is lost.
The claudeception skill will decide whether to actually create a new
skill based on its quality criteria.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EOF
