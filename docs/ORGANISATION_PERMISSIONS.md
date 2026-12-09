# Organisation permissions

| Operation | Owner | Administrator | Team manager | Member |
| --- | --- | --- | --- | --- |
| Read organisation workspace | Yes | Yes | Yes | Yes |
| Edit general organisation settings | Yes | Yes | — | — |
| Set manager competency policy | Yes | — | — | — |
| Transfer ownership or archive | Yes | — | — | — |
| Invite, confirm, change or remove administrators | Yes | — | — | — |
| Invite, confirm, change or remove managers and members | Yes | Yes | — | — |
| View member records | All organisation memberships | All organisation memberships | Active members in assigned teams and self | Self |
| Manage teams and team links | Yes | Yes | — | — |
| See team details | All | All | Assigned teams | Own teams |
| Manage job profiles and assignments | Yes | Yes | — | — |
| Define or revise competencies | All scopes | All scopes | Assigned team if owner enabled the policy | — |
| Create or cancel learning assignments | All active members | All active members | Assigned teams | — |
| Share and withdraw personal assessment evidence | Own | Own | Own | Own |
| Record self-reported completion | Own | Own | Own | Own |
| View competency analytics and reports | Organisation | Organisation | Assigned teams and self | Self |
| Export CSV | Organisation | Organisation | Assigned teams and self | — |

A valid team-manager role and a team link are both required for access to other team members. A job profile defines competency scope independently of authorization roles. Members can hold different permissions in different organisations. Django staff and superuser flags are independent of all organisation roles.

The owner is protected from removal and ordinary role editing. A transfer requires a different active member. The former owner becomes an administrator. Member removal becomes effective on the next scoped request. Workspace data already viewed or downloaded cannot be recalled.
