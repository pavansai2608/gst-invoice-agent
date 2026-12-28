# Design

## Who it is for

The owner or accountant of a small Indian business checking supplier bills, often between other
jobs, sometimes on a phone. The screen has one job: fix and approve a doubtful bill quickly and with
confidence, then get approved bills into Tally.

## Direction: the purchase register

A working register, not a marketing page. A white sheet ruled with thin lines, figures lined up on
the right, a double rule under the total as accountants write it. Lists are tables, not cards.
The one memorable element is the amounts column on the invoice page; everything else stays quiet.

## Colour

One light theme. Colour means something; it is never decoration.

| Token | Value | Use |
|---|---|---|
| Page | `#F5F6F4` | behind the sheet |
| Sheet | `#FFFFFF` | work surface |
| Ink | `#1B1F24` | text |
| Quiet ink | `#565E68` | secondary text |
| Rule | `#D9DEDA` | dividing lines |
| Field border | `#848E87` | borders of inputs, dark enough to see |
| Stamp blue | `#1D4E89` | links, buttons, focus ring |
| Check amber | `#8A5300` on `#FFF3D6` | a value or bill a person must check |
| Approved green | `#1B6B43` on `#E6F3EB` | approved |
| Problem red | `#B3261E` on `#FDECEA` | failed reads, rejection, errors |

Status is always written in words as well as coloured.

## Type

IBM Plex Sans (400, 500, 600) with tabular figures for every amount, date and GSTIN. Sizes: 13 for
table labels, 15 for body, 16 in inputs (so phones do not zoom), 20 and 24 for headings. Sentence
case everywhere; no all-caps labels.

## Space and shape

4 px scale. Table rows 48 px, controls 40 px on desktop and 44 px on phones. Corner radius 6 px on
controls, 0 on the ruled tables. No shadows except on dialogs and the phone action bar.

## Layout

```
Header   GST purchase register | To review 7 | Approved          Add invoice
Queue    Vendor            Number      Date       Amount   What to check
Invoice  [ document pages        ] | [ checks to fix          ]
         [ (sticky, scrolls)     ] | [ supplier, invoice      ]
                                     [ amounts, ledger column ]
                                     [ line items             ]
                                     [ Reject       Approve   ]
```

On phones the queue becomes a ruled list, the invoice page switches between "Details" and
"Document", and Approve and Reject stay at the bottom of the screen.

## Words

Say what happened and what to do: "Read again", "Approve", "Download for Tally". Errors name the
problem and the fix. Empty lists say how to add the first invoice.

## Avoid

Gradients, glass effects, hero banners, emoji as icons, rows of big-number tiles, identical card
grids, centred body text. Icons are Lucide and always sit beside a word.

## Sources used

The frontend-design and ui-ux-pro-max skills (their suggested dark dashboard palette was not used),
shadcn/ui components and Lucide icons. The built screens were reviewed against Vercel's Web
Interface Guidelines.
