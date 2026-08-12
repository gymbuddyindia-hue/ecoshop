# Eco-Shop conventions

## No em dashes in anything a person reads

Never use an em dash (`—`) in user-facing text. That covers every string in the
dashboard and the apps: page titles, headings, modal titles, button labels,
helper text, empty states, validation and error messages, plus the handover and
office guides given to the department.

Em dashes read as AI-generated writing, and this software must not look
AI-made to the client.

Use a colon, a comma, brackets, or two sentences instead:

| Instead of | Write |
|---|---|
| `Photos — Potato` | `Photos: Potato` |
| `Not set yet — deliverers cannot show a QR.` | `Not set yet. Deliverers cannot show a QR.` |
| `Tomato — sold in Kg` | `Tomato (sold in Kg)` |

Before committing, check nothing new has crept in:

```bash
grep -rn "—" dashboard/src backend/apps backend/templates android/app/src/main
```

Hits inside code comments are tolerated; hits inside a quoted string, a template,
or a Markdown guide are not.

## Writing style for user-facing text

The readers are agricultural office staff and farmers in Makkaraparamba, many
using a smartphone app for the first time, reading English as a second language.

- Short, plain sentences. Say what the button does.
- No jargon, no marketing voice, no exclamation marks.
- Explain the consequence when it matters ("This is a soft delist, the record is
  kept").
