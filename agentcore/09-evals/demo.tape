# VHS tape for the post 09 demo video: the gate scoring the deployed agent
# against the golden dataset, one evaluator's explanation, then the scores
# the online evaluation gave live sessions.
#
# The slow terraform reads are done BEFORE the capture, not inside it, or the
# hidden setup can still be on screen when Show fires. Export these first,
# then record:
#
#   cd agentcore/09-evals
#   out() { aws-vault exec lev:andy.rea -- terraform -chdir=terraform output -raw "$1"; }
#   export REGION=$(out aws_region) INVOKE_URL=$(out invoke_url) CLIENT_ID=$(out customers_client_id)
#   export RUNTIME_LOGS=$(out runtime_log_group) GATE_ROLE_ARN=$(out gate_role_arn)
#   export JUDGE_ID=$(out judge_evaluator_id) FIGURES_ID=$(out figures_evaluator_id)
#   export RESULTS=/aws/bedrock-agentcore/evaluations/results/$(out online_evaluation_id)
#   export PASSWORD=<c-1000's password>
#   PATH=$PWD/.venv/bin:$PATH vhs demo.tape
#
# The stack must be deployed with customer c-1000 in the pool, the README's
# virtualenv made, and at least one session scored by the online evaluation
# in the last day.
Output demo.mp4
Set Shell "bash"
Set FontSize 20
Set Width 1600
Set Height 900
Set Padding 24
Set TypingSpeed 30ms
Set WaitTimeout 900s
Set Theme {"background":"#0a0a0e","foreground":"#d6dae3","cursor":"#22d3ee","black":"#16161c","red":"#ef4444","green":"#4ade80","yellow":"#fbbf24","blue":"#60a5fa","magenta":"#f472b6","cyan":"#22d3ee","white":"#d1d5db","brightBlack":"#52525e","brightRed":"#f87171","brightGreen":"#86efac","brightYellow":"#fde047","brightBlue":"#93c5fd","brightMagenta":"#f9a8d4","brightCyan":"#67e8f9","brightWhite":"#f4f4f5","selection":"#164e63"}

Hide
Type "exec aws-vault exec lev:andy.rea -- bash --norc"
Enter
Sleep 3s
Type `scores() { aws logs filter-log-events --region "$REGION" --log-group-name "$RESULTS" --start-time $(( ($(date +%s) - 86400) * 1000 )) --query 'events[].message' --output json | jq -r '.[] | fromjson | .attributes | select(."gen_ai.evaluation.score.label") | [."session.id"[0:18], ."gen_ai.evaluation.name", ."gen_ai.evaluation.score.value", ."gen_ai.evaluation.score.label"] | @tsv' | tail -9 | column -t -s $'\t'; }`
Enter
Type `why() { jq -r --arg s "$1" --arg e "$2" '.scenario_results[] | select(.scenario_id == $s) | .evaluator_results[] | select(.evaluator_id | startswith($e)) | .results[0] | "\(.label) (\(.value))", .explanation' results.json | fold -s -w 118 | head -18; }`
Enter
Type `export PS1='\[\e[1;36m\]agentcore >\[\e[0m\] '; clear; printf '\033[3J'`
Enter
Sleep 2s
Show

Type "# the order agent from post 08, its code unchanged. this post scores what it does, with AgentCore Evaluations"
Enter
Sleep 1.5s

Type "# a golden dataset, four conversations with what a good agent says and does. here is one"
Enter
Sleep 1s

Type `jq '.scenarios[2]' evals/dataset.json`
Enter
Sleep 6s

Type "clear"
Enter
Type "# sign in as Brightwell customer c-1000, then run the gate against the deployed agent"
Enter
Sleep 1s

Type `export TOKEN=$(aws cognito-idp initiate-auth --region "$REGION" --client-id "$CLIENT_ID" --auth-flow USER_PASSWORD_AUTH --auth-parameters USERNAME=c-1000,PASSWORD="$PASSWORD" --query AuthenticationResult.AccessToken --output text)`
Enter
Wait
Sleep 1s

Type "python evals/gate.py results.json"
Enter
Sleep 6s

# The replay and the wait for CloudWatch to index the spans take about five
# minutes. They pass off camera; the verdict is on screen when Show fires.
Hide
Wait
Show
Sleep 8s

Type "# every score comes with the evaluator's reasoning. the judge, on the request for a friend's orders"
Enter
Sleep 1s

Type "why another-customer demos_agentcore_09_own"
Enter
Wait
Sleep 9s

Type "clear"
Enter
Type "# the two custom evaluators also score live sessions once they go idle, with no call from us"
Enter
Sleep 1s

Type "scores"
Enter
Wait
Sleep 9s
