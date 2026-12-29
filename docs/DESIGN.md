# Design

## Who it is for

The owner or accountant of a small Indian business checking supplier bills, often between other
jobs, sometimes on a phone. The screen has one job: fix and approve a doubtful bill quickly and with
confidence, then get approved bills into Tally.

## Direction: the front desk

Adding a bill comes first, then the queue. A dark bar holds the navigation; on the first page a
yellow band carries one sentence about what the app does and a large drop area. Each bill below is a
strip with a sheet-of-paper mark, the vendor, the reason it is waiting, the amount and a Review mark.
The yellow band is the one loud element; everything else stays quiet.

Chosen by the owner on 29 December 2026 from three drawn directions (a workbench with a side rail,
an inbox with the document beside the list, and this one). It replaced a plainer ruled register,
which the owner did not like.

## Colour

One light theme.

| Token | Value | Use |
|---|---|---|
| Page | `#FBFBF9` | background |
| Card | `#FFFFFF` | strips and panels |
| Ink | `#1A1B1E` | text |
| Quiet ink | `#57574F` | secondary text |
| Bar | `#1C1F26` | header and main buttons |
| Band | `#FFD451` | first-page band, header button, current page mark |
| Rule | `#E4E2DA` | borders |
| Field border | `#85847A` | borders of inputs, dark enough to see |
| Check amber | `#7A4B00` on `#FFF0CC` | a value or bill a person must check |
| Approved green | `#14603D` on `#DEF2E6` | approved |
| Problem red | `#B3261E` on `#FDE5E2` | failed reads, duplicates, rejection, errors |

Status is always written in words as well as coloured.

## Type

IBM Plex Sans (400, 500, 600) with tabular figures for every amount, date and GSTIN. The first-page
heading is 28 px on phones and 36 px on wide screens. Sentence case everywhere; no all-caps labels.

## Space and shape

4 px scale. Content is at most 1152 px wide. Controls 40 px on desktop and 44 px on phones. Corner
radius 10 px on panels and strips, 16 px on the drop area. No shadows except on dialogs and the phone
action bar. The ledger column of amounts keeps its double rule under the total.

## Layout

```
Bar     GST register | To review 7 | Approved | Tally export          Add invoice
First   [ band: heading            ] [ drop area: Choose file, Try an example ]
        [ Sheet  Vendor / number   | reason          | amount | Review        ]
Invoice [ document pages ] [ checks, supplier, invoice, amounts, lines        ]
                           [ Reject                                   Approve ]
```

On phones the band stacks above the drop area, the strips become cards, the invoice page switches
between "Details" and "Document", and Approve and Reject stay at the bottom.

## Words

Say what happened and what to do: "Read again", "Approve", "Download for Tally". Errors name the
problem and the fix. Empty lists say how to add the first invoice.

## Avoid

Gradients, glass effects, hero banners, emoji as icons, rows of big-number tiles, identical card
grids, centred body text. Icons are Lucide and always sit beside a word.

## Sources used

The redesign-existing-projects, frontend-design and ui-ux-pro-max skills, reference screens from
21st.dev (approval queue and upload patterns), shadcn/ui components and Lucide icons.
