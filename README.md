# Terminal AI news app

## Description
Get daily headlines and summaries for today's news. 
I didn't want to spend money on API reqs and I already have a claude pro subscription so wired this up using Claude Code. 

## Motivation
Two main reasons: As a student I get lazy reading the news and _I think_ its important to read the news. 
And I wanted to refresh myself on how you would build an AI tool. Most apps imo are just a wrapper. 

Steps are: 
- (1) get LLM API - brain 
- (2) build interface/display - view 
- (3) model - the logic of the data. E.g. in this example, fetch headlines from news apis and store in dict.
- (4) Model -> LLM -> Display

## Requirements
- pip install feedparser
- claude code installed and on PATH

## Note
- Do not run claude with `--bare` because it removes OAuth and you won't be able to query with claude. 
