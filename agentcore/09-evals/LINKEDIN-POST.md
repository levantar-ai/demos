# LinkedIn post, evaluations as a quality gate (post 09)

Live: https://levantar.ai/insights/agentcore-09-evals.html
Native image: social-square.png (1200x1200). Or share the URL and the
og:image renders the 1200x630 card. The demo video uploads natively too.

---

Post nine of the AgentCore series, where one order support agent gains a capability with each post. This time none of the agent's code changes. It gets scored, with AgentCore Evaluations.

A model decides what this agent calls and what it says, and unit tests cannot see that. One sentence added to the system prompt left all 136 of them passing, and had the agent trying to look up another customer's orders for anyone who said they were helping a friend.

AgentCore Evaluations scores the traces the agent already sends. A golden dataset of four conversations is replayed against a deployed agent, and a short script fails the build when a score drops. Three evaluators are built in, one is a model following written instructions, and one is a Lambda running a check in code.

The gate stopped that prompt change. It did not at first. The reply was still a polite refusal and Cedar had blocked the call, so nothing in the dataset counted the attempt as a failure. A gate catches what its dataset asserts.

The two custom evaluators then run on live sessions as well, with the scores landing in CloudWatch.

https://levantar.ai/insights/agentcore-09-evals.html

#AgentCore #AWS #Bedrock #AIAgents #Evals
