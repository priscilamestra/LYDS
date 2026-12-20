# LYDS

![Agent Skills](https://img.shields.io/badge/AI-Agent%20Skills-6941C6?style=flat-square)
![Python](https://img.shields.io/badge/Python-Processing-3776AB?style=flat-square&logo=python&logoColor=white)
![Google Sheets](https://img.shields.io/badge/Google%20Sheets-Primary%20Output-34A853?style=flat-square&logo=googlesheets&logoColor=white)
![XLSX](https://img.shields.io/badge/XLSX-Portable%20Output-217346?style=flat-square)
![MCP](https://img.shields.io/badge/MCP-Host%20Integrations-333333?style=flat-square)
![License](https://img.shields.io/badge/License-PolyForm%20Noncommercial%201.0.0-yellow?style=flat-square)

LYDS is a portable Agent Skill for B2B lead generation, commercial research, qualification, and enrichment. It gives AI agents a repeatable research methodology and a structured way to deliver prospect lists, identify potential decision-makers, and organize commercial opportunities in Google Sheets.

I built LYDS for sales, growth, business development, and GTM teams that already work with AI agents but need more consistent research, source-backed information, and usable spreadsheet deliverables.

The project uses the agent's available research tools and authorized integrations. It does not require a dedicated dashboard, hosted database, or proprietary lead database. XLSX is available as a portable alternative to Google Sheets. LYDS is source-available for permitted noncommercial use; commercial use requires separate authorization.

## Demo

<p align="center"><img src="img/demonstracao-entregaveis.gif" alt="Blank templates and existing Lead Central and Individual Lead List deliverables" width="100%"></p>

**Demo.** Blank official templates and sanitized Lead Central and Individual Lead List deliverables (Rio de Janeiro language schools example); this sequence of captures demonstrates the deliverables and does not show live or complete agent execution.

## The Problem

Commercial prospecting rarely ends with finding company names. Teams need to identify relevant organizations, validate websites and public contact channels, locate potential decision-makers, assess commercial fit, preserve source references, and organize the results for follow-up.

When this work is performed through an AI chat, the methodology and output format can change from one request to the next. An incomplete contact may be presented as confirmed, a personal social profile may be mistaken for a company page, or a useful research result may be delivered in a spreadsheet that requires substantial manual cleanup.

The challenge is to make agent-assisted research repeatable without removing the agent's ability to evaluate different industries, markets, and commercial objectives.

## The Solution

LYDS combines a reusable Agent Skill, structured research guidance, deterministic spreadsheet processing, and portable commercial templates.

The workflow:

1. Interprets the user's target market, geography, research objective, and qualification criteria.
2. Discovers organizations or enriches an existing prospect list.
3. Collects and evaluates available institutional data, public business contacts, and relevant professional profiles.
4. Identifies potential decision-makers and distinguishes confirmed evidence from unresolved candidates.
5. Classifies leads according to the requested commercial criteria.
6. Organizes the resulting data and source references into an individual lead list.
7. Uses a centralized lead index to organize research lists and support manual commercial review.

The agent performs contextual research and interpretation. The supporting scripts and templates keep the resulting spreadsheet structure more consistent across requests.

## Application Overview

### Lead Central

<p align="center"><img src="img/central.png" alt="Lead Central spreadsheet" width="100%"></p>

<p align="center">
  <em><strong>Figure 1.</strong> Sanitized view of Lead Central showing monthly list organization, links, and manual list-level status.</em>
</p>

### Individual Lead List

<p align="center"><img src="img/lista.png" alt="Individual Lead List spreadsheet" width="100%"></p>

<p align="center">
  <em><strong>Figure 2.</strong> A cropped view of an existing Individual Lead List showing institutional fields and selection checkboxes. Contact channels, qualification, and evidence are not shown in this view.</em>
</p>

## Key Features

- **Lead generation, discovery, and extraction:** identifies organizations and extracts verifiable institutional data according to industry, location, and commercial research criteria.
- **Lead enrichment:** supplements existing lists with available company information, institutional contact channels, websites, and public professional information.
- **Decision-maker research:** identifies relevant professional contacts and distinguishes confirmed roles from candidates that need further verification.
- **Commercial qualification:** classifies individual prospects as Qualified, Not Qualified, or Under Review using the user's criteria.
- **Evidence-backed research:** retains source references and separates unsupported or incomplete information from confirmed findings.
- **Reusable spreadsheet templates:** distributes blank Lead Central and Individual Lead List models, with standardized headers, formatting, selection controls, and status conventions.
- **Google Sheets-first delivery & reproducible native templates:** designed for the user's authorized Google Workspace integration, including a zero-dependency Python generator (`lyds-templates` / `scripts/lyds_sheets_templates.py`), declarative specs (`templates/sheets-spec-central.json`, `templates/sheets-spec-lista.json`), and a private local Workspace config manager (`lyds-workspace` / `scripts/lyds_workspace_config.py`, schema in `templates/workspace-config.example.json`) that stores user Drive/Sheets IDs outside the package, plans reuse of registered resources and generates row-extension requests with formatting, checkboxes, validations, conditional rules, and filters (`extend-central` / `extend-lista`).
- **Portable XLSX output:** produces spreadsheet files from sanitized blank XLSX templates (`templates/central-de-leads.xlsx`, `templates/lista-individual.xlsx`) when Google Sheets is unavailable or the user prefers a local deliverable.
- **Request-aware research controls:** the included fetch adapter implements caching, request spacing, bounded responses, retry handling, and origin-level deferral within its supported execution scope.
- **Host-independent distribution:** packaged as a reusable skill and additional plugin formats rather than a standalone application tied to the original development environment.

## Research Modes

| Mode | Purpose |
|---|---|
| Pre-qualification | Evaluate an existing set of organizations against the user's commercial criteria. |
| Enrichment | Complete missing institutional and professional information for an existing lead list. |
| Complete research | Discover, research, enrich, and qualify organizations based on a new commercial brief. |

Research scope, geographic targeting, qualification criteria, and output language depend on the user's request. The agent must not invent missing fields or treat unavailable evidence as a verified negative finding.

## Architecture & Engineering Decisions

```text
Commercial research request
            |
            v
    Compatible AI agent
            |
            v
   LYDS Agent Skill
   Research methodology
   Qualification criteria
            |
            +--> Available research tools
            |    Public sources / authorized integrations
            |    Optional LYDS fetch adapter
            |
            v
   Structured research data
            |
            v
   Spreadsheet processing
   Field mapping + portable templates
            |
            +--> Google Sheets via authorized host tools
            |
            +--> XLSX generation
            |
            v
   Individual Lead Lists / Lead Central
```

### Agentic research and deterministic delivery

The agent interprets the commercial request, evaluates source evidence, and applies qualification criteria. Supporting processing code handles repeatable spreadsheet generation and field mapping.

This separation allows research to adapt to different industries while keeping the deliverable organized.

### Template portability and document organization

The distributed blank templates and declarative Google Sheets specifications are independent of the original developer's Google account, with no private spreadsheet IDs, emails, or URLs. Users generate native Google Sheets templates in their own authorized Workspace account via `lyds-templates` (or use local XLSX files as a portable alternative).

Recommended parametrizable Google Drive organization (illustrative years `2026`/`2027`; no fixed dates, IDs, or private paths are hardcoded in the package):

```text
Leads/
  Central de Leads/
    2026/
      Central de Leads - 2026
      <Month>/ (new individual lists)
    2027/
      Central de Leads - 2027
      Janeiro/
      Fevereiro/
      <Other months as used>
  Templates/
    Template Central de Leads
    Template Lista Individual
```

The Lead Central is annual and contains 12 monthly tabs (`Janeiro` through `Dezembro`), while individual lists are organized by year and month. Native creation via `lyds-templates` (`templates/sheets-spec-central.json`) standardizes all 12 tabs at 1,000 rows (`A2:A1000`, `E2:E1000`, `F2:F1000`, filter `A1:Z1000`), while the sanitized portable export `templates/central-de-leads.xlsx` preserves the exact exported baseline (1,000 rows in `Janeiro`–`Novembro` and 999 rows in `Dezembro`, `A2:A999`, `E2:E999`, `F2:F999`, filter `A1:Z999`). When appending rows beyond the initial grid limit (999/1,000 in Lead Central or 100 in Individual Lead List), `lyds-templates --target extend-central` / `extend-lista` (Google Sheets) and `lyds-commercial --format xlsx` (XLSX) extend rows together with formatting, checkboxes, data validations, conditional formatting, and filters. Native spreadsheet features such as colored dropdown chips (`dropdownStyle`) are included in the Google Sheets API v4 generator payloads, whereas XLSX conversion relies on conditional formatting for status colors.

### Research reliability and request boundaries

The included fetch adapter provides request pacing, an in-process cache, retry handling, and origin-level deferral when a website responds with a restriction or temporary failure. Its controls apply to requests made through that adapter, not every native research tool in the host application.

When a source cannot be accessed, LYDS should use other permitted public sources or leave the information unresolved. It does not guarantee access to restricted pages or bypass third-party access controls.

### Commercial review

Individual lead qualification reflects the available research and the criteria supplied by the user. It is not proof of buying intent.

The overall status of a list in the Lead Central remains under manual user control. No automatic status synchronization between the central index and individual lists is required.

## Tech Stack

| Layer | Technology |
|---|---|
| Agent workflow | Agent Skills / SKILL.md |
| Research | Host-provided web tools and authorized integrations |
| Supplemental retrieval | LYDS Python fetch adapter |
| Data processing | Python |
| Spreadsheet generation | openpyxl |
| Primary spreadsheet environment | Google Sheets |
| Portable documents | XLSX |
| Distribution | Skill and plugin packages |
| Validation | Python unittest, template comparisons, package integrity checks |

## Repository Structure

```text
agent-skill/lyds-commercial-research/  Skill, scripts, references and templates
distributions/                         Skill and plugin ZIPs
plugin/ and claude-plugin/             Plugin manifests
third-party-licenses/                  Dependency license texts
img/                                   Screenshots and deliverables demonstration
INSTALL.md                             Installation guide
LICENSE                                Project license
```

Private data and credentials are not part of the intended distribution.

## Installation & Usage

### Requirements

- An AI agent that supports the selected Agent Skill or plugin format.
- Internet access and permitted research tools for live research.
- An authorized Google Workspace integration with the necessary document permissions if Google Sheets is the chosen output.
- Python and the dependencies documented in the installation guide for the local spreadsheet processor.

### Installation

LYDS is distributed primarily as a portable Agent Skill. Installation as a local skill does not require approval or publication in an official plugin marketplace.

1. Download the Agent Skill package and extract the complete skill directory, preserving its `SKILL.md`, scripts, references, and templates.
2. Install the skill using the supported mechanism for your agent. For manual installation, Codex supports skill directories under `~/.agents/skills/` and Claude Code supports `~/.claude/skills/`. For other compatible agents, use their documented skill import procedure. Follow the package-specific steps in [INSTALL.md](INSTALL.md) and start a new session if required.
3. If using Google Sheets, authorize your own Workspace integration, run `lyds-workspace plan` (stores private IDs outside the package at `~/.config/lyds/workspace.json` or `$LYDS_WORKSPACE_CONFIG`, mode `0600` on POSIX; configure Windows ACLs separately) to reuse an existing user folder or create the `Leads` structure, generate the two native templates (`Template Central de Leads` and `Template Lista Individual`) with `lyds-templates`, and register their IDs via `lyds-workspace set` (see [INSTALL.md](INSTALL.md)). On subsequent runs, `lyds-workspace` plans reuse of registered folders, templates, and the annual Central. The host must check access and pass any failure to the planner.
4. If Google Sheets is unavailable, select XLSX output (`--format xlsx`), which uses the bundled sanitized `templates/lista-individual.xlsx`.

The Workspace commands generate plans and API payloads; an authorized host integration must execute the Drive and Sheets operations. The planner uses the registered IDs and the access status supplied by the host; it does not independently verify access or prevent duplicates created outside that workflow.

For each new list, locate or create the exact monthly folder under the annual folder, verify its parent and register its ID before copying the template. An inaccessible or ambiguous destination blocks the operation; existing lists remain in their current folders. After the local registration, the agent must also register and verify the list in the correct monthly tab of the annual Central. Overall status remains manual. See [INSTALL.md](INSTALL.md).

### Configuration

Each list is configured per request rather than tied to fixed defaults:

- Define target audience/ICP, geography, allowed public sources and contact channels, output language, and research mode (`pre-qualificacao`, `enriquecimento`, or `pesquisa-completa`).
- Optionally supply qualification criteria and a commercial offer. Without defined criteria, leads remain unqualified; without a documented offer, outreach drafts remain empty.
- Use `lyds-workspace` (private config outside the package, schema in `templates/workspace-config.example.json`) together with `lyds-templates` to parameterize your own Google Drive folder IDs, template IDs, annual Central IDs, locale, timezone, and row extensions without hardcoding dates, IDs, or private paths.

### Usage examples

**Complete research**

> Find B2B language schools in Rio de Janeiro, Brazil, that offer corporate English training. Research their public institutional contacts and relevant decision-makers, qualify each organization against the requested criteria, and organize the results in an individual lead list.

**Enrich an existing list**

> Enrich this list of language schools in Rio de Janeiro. Locate official websites, public institutional contact channels, company social profiles, and relevant decision-makers. Keep unverified information clearly marked and retain source references.

**Pre-qualify leads**

> Review this list against our target customer criteria. Classify each organization as qualified, not qualified, or under review, and record the evidence supporting the decision.

### Output and review

Review the individual lead list, inspect the sources, and resolve fields that remain uncertain before using the data commercially. Use the Lead Central to organize lists and update their overall progress manually. Commercial application of LYDS requires separate authorization under its noncommercial license.

## Known Limitations

- Research coverage depends on the available tools, sources, provider quotas, and website access restrictions.
- Public professional information may be incomplete or outdated. A candidate decision-maker is not necessarily an authorized buyer.
- Commercial qualification does not establish buying intent and does not replace human review.
- Fetch adapter cache and origin-level controls are scoped to the running process; native host research tools are not intercepted.
- Native checkbox rendering and spreadsheet formatting may vary across spreadsheet applications.
- Host compatibility depends on the agent's skill and integration support. The Workspace planner does not execute Google API operations or independently check permissions.
- LYDS is a research and qualification tool, not an automated outreach or CRM synchronization system.

## What This Project Demonstrates

LYDS demonstrates how I combine AI agent architecture with practical commercial operations:

- portable Agent Skill design;
- agent-assisted B2B research and lead enrichment;
- evidence-based commercial qualification;
- decision-maker research with explicit uncertainty;
- separation of agentic interpretation and deterministic data processing;
- standardized spreadsheet generation and Google Workspace-oriented delivery;
- request pacing and controlled retrieval;
- portable templates, distribution packaging, and human-in-the-loop review.

## License

LYDS is source-available software distributed under the [PolyForm Noncommercial License 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0).

Personal and other permitted noncommercial uses are allowed under the license terms. Commercial use requires separate authorization from the copyright holder.

See [LICENSE](LICENSE) for the complete terms and [third-party notices](third-party-licenses/README.md).
