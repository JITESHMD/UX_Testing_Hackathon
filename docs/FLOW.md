# Application flow

```mermaid
flowchart TD
    U([You]) --> LOGIN[Sign in<br/>database account]
    LOGIN --> DASH[Dashboard<br/>testing statistics]
    DASH --> NEW[New test<br/>URL + website test account]
    NEW --> CR

    subgraph D[LangGraph graph 1: discovery]
      CR[Crawler agent<br/>signs in, clicks through screens,<br/>screenshots, accessibility, keyboard] --> DOC[Documenter agent<br/>functions, fields, flows, limits] --> TG[Test generator agent]
    end

    DOC --> PDF[[Functionality document PDF]]
    TG --> AP{{You edit and approve the tests}}
    AP --> EX

    subgraph E[LangGraph graph 2: execution]
      EX[Executor agent<br/>signs in when a test needs it] --> P1[Elderly]
      EX --> P2[Elderly / Low-Vision<br/>accessibility]
      EX --> P3[Impatient Power User<br/>efficiency]
      P1 & P2 & P3 --> V[Verifier in code<br/>Pass / Fail / Blocked + evidence] --> AN[Analyst agent<br/>de-duplicate, score, suggest fixes]
    end

    AN --> RV{{UX lead: accept / edit / dismiss}}
    RV --> REP[Audit log and report]
    CR & P1 & P2 & P3 <-->|MCP| MCP[Playwright MCP] <--> SITE[(Website under test)]
    DOC & TG & P1 & P2 & P3 & AN -.->|only when a model is set| LLM[LiteLLM: AI model]
```

## One persona step
`read page -> screenshot -> axe (new screens) -> persona decides -> act (mouse or Tab/Enter) -> record result -> check patience`

## Severity score
`4 x (personas affected / personas run) + 3 x (made someone give up) + 2 x WCAG weight (A 1.0, AA 0.7, AAA 0.4) + confusion/5`

7 or more is critical, 5 high, 3 medium, below that low.
