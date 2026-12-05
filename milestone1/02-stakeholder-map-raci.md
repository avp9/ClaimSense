# Stakeholder Map and RACI

Names and titles are fictional placeholders. Replace with your own.

## Stakeholder map
| Role in engagement | Person (placeholder) | Title | Interest | Influence |
|---|---|---|---|---|
| **Approver** (signs scope, SoW, go-live) | Maria Alvarez | Head of Motor Claims | Throughput and consistency of first decisions | High |
| **Reviewer of co-pilot output** (confirms every outcome) | Daniel Okafor | Senior Licensed Adjuster | Accuracy; personally accountable for outcomes | High |
| **Daily user** | Priya Nair | Claims Handler, motor | Faster first pass; does not want extra rework | Medium |
| **Can block rollout** | Tom Reyes | Chief Information Security and Compliance Officer | Access control, audit trail, regulatory defensibility | Veto |
| System owner, claims management | Lee Chen | IT Lead, Claims Platform | API stability, write safety | Medium (can block integration) |
| System owner, policy admin and documents | Sara Kim | IT Lead, Policy and Content | Data access boundaries | Medium (can block integration) |
| Fraud / special investigations | Hugo Brandt | SIU Manager | Receives routed claims; false-route cost | Medium |

**Rollout blocker:** the compliance and security officer (Tom Reyes) has veto. IT leads can block system access.

## RACI
R = Responsible, A = Accountable, C = Consulted, I = Informed

| Activity | Approver (Alvarez) | Reviewer (Okafor) | Daily user (Nair) | Compliance (Reyes) | IT leads | SIU (Brandt) | FDE (you) |
|---|---|---|---|---|---|---|---|
| Approve charter and scope | A | C | I | C | I | I | R |
| Define success criteria | A | C | C | I | I | C | R |
| Provide system access and data shapes | I | I | I | C | A/R | I | C |
| Define access-control rules | I | I | I | A | C | I | R |
| Label gold evaluation cases | I | A/R | C | I | I | C | R |
| Review co-pilot output per claim | I | A/R | R | I | I | I | I |
| Define fraud routing criteria | C | C | I | C | I | A | R |
| Approve go-live / rollout | A | C | I | A (veto) | C | I | R |
| Operate and monitor after handover | A | I | I | C | R | I | R |

Rule: every activity has exactly one A (go-live has two, because compliance holds a veto and the approver owns the business decision; record this as a decision).
