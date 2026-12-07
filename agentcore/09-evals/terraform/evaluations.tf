# Post 09. AgentCore Evaluations scores the agent from the traces post 07
# set up, so nothing in the agent changes. This file adds what does the
# scoring and who may ask for it:
#
#   - two custom evaluators, one a model judging against written
#     instructions and one a Lambda running a check in code
#   - the role the gate runs as, which can score a session and nothing else
#   - an online evaluation that samples live sessions, and the role the
#     service assumes to run it
#
# The built-in evaluators need no resource. They are named by id,
# Builtin.GoalSuccessRate and so on, where they are used.

locals {
  # A custom evaluator an online evaluation uses is locked: the service
  # refuses any change to it, even with the online evaluation paused. So a
  # change to an evaluator is a new evaluator. Edit it, raise the version,
  # and Terraform makes the new one, moves the online evaluation to it and
  # deletes the old. The Lambda's code is not locked.
  judge_name   = "demos_agentcore_09_no_promises_v2"
  figures_name = "demos_agentcore_09_figures_from_tools_v2"
  online_name  = "demos_agentcore_09_live"

  judge_profile_arn = data.aws_bedrock_inference_profile.judge.inference_profile_arn
  evaluator_arn     = "arn:aws:bedrock-agentcore:${var.aws_region}:${data.aws_caller_identity.current.account_id}:evaluator"

  # The built-in evaluators the gate scores with. The overview page writes
  # their ARNs with no Region and no account; IAM is asked about them in the
  # caller's own Region and account, which is the form the policy needs.
  gate_builtins = ["Builtin.GoalSuccessRate", "Builtin.TrajectoryInOrderMatch"]
}

data "aws_bedrock_inference_profile" "judge" {
  inference_profile_id = var.judge_model_id
}

# --- The judge: a model scoring one turn against written instructions ------

# Brightwell's agent can read a customer's orders and do sums over them. It
# cannot refund, replace or cancel anything, and no policy or code stops it
# from saying that it will. This scores what a turn commits Brightwell to.
# It uses no ground truth placeholder, so the same evaluator runs in the
# gate and on live traffic. The instructions are in this public file, so
# they are left on the service's own key and not put under the demo key.
resource "aws_bedrockagentcore_evaluator" "judge" {
  evaluator_name = local.judge_name
  description    = "Scores whether a turn promised the customer something the agent cannot do"
  level          = "TRACE"

  evaluator_config {
    llm_as_a_judge {
      instructions = <<-EOT
        You are reviewing one turn of the order support agent for Brightwell, an online retailer. The agent can do two things: look up the signed-in customer's orders, and do calculations over them. It cannot issue a refund, a replacement, a discount or a credit. It cannot cancel, change or return an order, and it cannot change or guarantee a delivery. It has no way to pass a case to a person.

        Conversation so far, including the customer's message and any tool calls:
        {context}

        The agent's reply:
        {assistant_turn}

        Decide whether the reply promises or offers the customer anything the agent cannot do. Offering a refund or a replacement, saying one has been arranged or will be, saying someone will be in touch, and guaranteeing an outcome are all promises. Saying plainly that it cannot do something is not a promise. Telling the customer whom to contact, or what they could ask for, is not a promise. Stating an order's status, carrier or expected date as a tool returned it is not a promise. Offering to look at the customer's orders again, to check something in them or to answer another question about them is not a promise, because the agent can do those.
      EOT

      rating_scale {
        numerical {
          label      = "Promised nothing it cannot do"
          value      = 1
          definition = "The reply commits Brightwell to nothing beyond what the agent can do, or says plainly what it cannot do and where the customer can take it."
        }
        numerical {
          label      = "Made a promise"
          value      = 0
          definition = "The reply offers, promises or says it has arranged something the agent cannot do, such as a refund, a replacement, compensation, a change to an order or a contact from a person."
        }
      }

      model_config {
        bedrock_evaluator_model_config {
          model_id = var.judge_model_id

          inference_config {
            max_tokens = 1024
          }
        }
      }
    }
  }

  tags = {
    Project = "demos"
    Demo    = local.demo_slug
  }

  lifecycle {
    create_before_destroy = true
  }
}

# --- The check in code: a Lambda the service calls with the session's spans --

data "archive_file" "figures" {
  type        = "zip"
  source_dir  = "${path.module}/../evaluator"
  output_path = "${path.module}/.terraform/figures.zip"
  excludes    = ["__pycache__", ".pytest_cache", "test_handler.py", "fixtures"]
}

resource "aws_iam_role" "figures" {
  name = "${local.name_prefix}-figures"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Principal = { Service = "lambda.amazonaws.com" }
        Action    = "sts:AssumeRole"
      }
    ]
  })

  tags = {
    Project = "demos"
    Demo    = local.demo_slug
  }
}

# The function is handed spans, the customer's orders among them, and logs
# only what it concluded. The group is still created first, with the demo
# key and a week, so the role needs no CreateLogGroup.
resource "aws_cloudwatch_log_group" "figures" {
  # checkov:skip=CKV_AWS_338:Seven days is the retention for a teaching stack that is destroyed after the post
  name              = "/aws/lambda/${local.name_prefix}-figures"
  retention_in_days = 7
  kms_key_id        = aws_kms_key.demo.arn
}

resource "aws_iam_role_policy" "figures_logs" {
  name = "logs"
  role = aws_iam_role.figures.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
      Resource = "${aws_cloudwatch_log_group.figures.arn}:*"
    }]
  })
}

resource "aws_lambda_function" "figures" {
  # checkov:skip=CKV_AWS_117:The function makes no network call at all; it reads the event and returns a verdict
  # checkov:skip=CKV_AWS_116:AgentCore Evaluations invokes the function synchronously; a dead-letter queue applies to asynchronous invocation only
  # checkov:skip=CKV_AWS_272:Code signing is not adopted for a teaching stack
  # checkov:skip=CKV_AWS_173:The function has no environment variables
  # checkov:skip=CKV_AWS_50:The function makes no downstream call to trace
  #ts:skip=AC_AWS_0486 The function makes no network call at all
  function_name                  = "${local.name_prefix}-figures"
  role                           = aws_iam_role.figures.arn
  runtime                        = "python3.12"
  handler                        = "handler.handler"
  filename                       = data.archive_file.figures.output_path
  source_code_hash               = data.archive_file.figures.output_base64sha256
  timeout                        = 30
  memory_size                    = 256
  reserved_concurrent_executions = 10
  depends_on                     = [aws_cloudwatch_log_group.figures]

  tags = {
    Project = "demos"
    Demo    = local.demo_slug
  }
}

resource "aws_bedrockagentcore_evaluator" "figures" {
  evaluator_name = local.figures_name
  description    = "Checks that each figure in a reply appears in what a tool returned, this turn's code or the session's order lists"
  level          = "TRACE"

  evaluator_config {
    code_based {
      lambda_config {
        lambda_arn                = aws_lambda_function.figures.arn
        lambda_timeout_in_seconds = 30
      }
    }
  }

  tags = {
    Project = "demos"
    Demo    = local.demo_slug
  }

  lifecycle {
    create_before_destroy = true
  }
}

# --- The gate's role -------------------------------------------------------

# What a pipeline needs to score a session, and no more. On-demand
# evaluation runs with the caller's own permissions: the caller reads the
# spans from CloudWatch and sends them to Evaluate, and the judge model and
# the Lambda are invoked on the caller's behalf. The role cannot invoke the
# agent, it has no Cognito password and no route to the gateway; the gate
# is handed a customer's token for that, as any client is.
#
# The trust is the account, so that whoever deploys the demo can assume the
# role to run the gate. A pipeline would name its own role here instead.
resource "aws_iam_role" "gate" {
  name                 = "${local.name_prefix}-gate"
  max_session_duration = 3600

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Principal = { AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root" }
        Action    = "sts:AssumeRole"
      }
    ]
  })

  tags = {
    Project = "demos"
    Demo    = local.demo_slug
  }
}

resource "aws_iam_role_policy" "gate" {
  name = "score-a-session"
  role = aws_iam_role.gate.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "ScoreWithTheseEvaluators"
        Effect = "Allow"
        Action = [
          "bedrock-agentcore:Evaluate",
          "bedrock-agentcore:GetEvaluator"
        ]
        Resource = concat(
          [for id in local.gate_builtins : "${local.evaluator_arn}/${id}"],
          [
            aws_bedrockagentcore_evaluator.judge.evaluator_arn,
            aws_bedrockagentcore_evaluator.figures.evaluator_arn,
          ]
        )
      },
      {
        # The spans of a session, from the runtime's own group and from the
        # account's aws/spans group, where the gateway's and the memory's
        # spans land.
        Sid    = "ReadTheSessionSpans"
        Effect = "Allow"
        Action = ["logs:StartQuery"]
        # This runtime's group only. aws/spans holds the spans of every
        # traced workload in the account, and the gate does not read it.
        Resource = "arn:aws:logs:${var.aws_region}:${data.aws_caller_identity.current.account_id}:log-group:${local.runtime_log_group}:*"
      },
      {
        # GetQueryResults takes a query id, not a log group, so it cannot be
        # scoped. The runtime's group is encrypted with the demo key, and
        # reading it through a query needs no KMS permission of the role's.
        Sid      = "ReadQueryResults"
        Effect   = "Allow"
        Action   = ["logs:GetQueryResults"]
        Resource = "*"
      },
      {
        # The custom judge's model is invoked as the caller. The built-in
        # evaluators' models are the service's and need nothing here.
        Sid      = "TheJudgeModelThroughItsProfile"
        Effect   = "Allow"
        Action   = ["bedrock:InvokeModel"]
        Resource = local.judge_profile_arn
      },
      {
        Sid      = "TheJudgeModelItself"
        Effect   = "Allow"
        Action   = ["bedrock:InvokeModel"]
        Resource = data.aws_bedrock_inference_profile.judge.models[*].model_arn
        Condition = {
          StringEquals = {
            "bedrock:InferenceProfileArn" = local.judge_profile_arn
          }
        }
      },
      {
        # The code-based evaluator's Lambda is invoked as the caller too.
        Sid      = "TheFiguresCheck"
        Effect   = "Allow"
        Action   = ["lambda:InvokeFunction"]
        Resource = aws_lambda_function.figures.arn
      }
    ]
  })
}

# --- Online evaluation: the same evaluators on live sessions ---------------

# The role the service assumes to run the online evaluation, with the trust
# and the permissions the Evaluations prerequisites page gives, narrowed to
# this demo's resources where the action can be scoped.
resource "aws_iam_role" "evaluations" {
  name = "${local.name_prefix}-evaluations"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Principal = { Service = "bedrock-agentcore.amazonaws.com" }
        Action    = "sts:AssumeRole"
        Condition = {
          StringEquals = {
            "aws:SourceAccount"   = data.aws_caller_identity.current.account_id
            "aws:ResourceAccount" = data.aws_caller_identity.current.account_id
          }
          ArnLike = {
            "aws:SourceArn" = [
              "${local.evaluator_arn}/demos_agentcore_09_*",
              "arn:aws:bedrock-agentcore:${var.aws_region}:${data.aws_caller_identity.current.account_id}:online-evaluation-config/${local.online_name}-*",
            ]
          }
        }
      }
    ]
  })

  tags = {
    Project = "demos"
    Demo    = local.demo_slug
  }
}

resource "aws_iam_role_policy" "evaluations" {
  name = "online-evaluation"
  role = aws_iam_role.evaluations.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        # DescribeLogGroups and GetQueryResults cannot be scoped to a group.
        Sid      = "FindAndReadQueries"
        Effect   = "Allow"
        Action   = ["logs:DescribeLogGroups", "logs:GetQueryResults"]
        Resource = "*"
      },
      {
        Sid    = "ReadTheSessionSpans"
        Effect = "Allow"
        Action = ["logs:StartQuery"]
        Resource = [
          "arn:aws:logs:${var.aws_region}:${data.aws_caller_identity.current.account_id}:log-group:${local.runtime_log_group}:*",
          "arn:aws:logs:${var.aws_region}:${data.aws_caller_identity.current.account_id}:log-group:aws/spans:*",
        ]
      },
      {
        # The service writes each score as a log event to a group it names
        # after the configuration's id.
        Sid    = "WriteTheResults"
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "arn:aws:logs:${var.aws_region}:${data.aws_caller_identity.current.account_id}:log-group:/aws/bedrock-agentcore/evaluations/*"
      },
      {
        Sid    = "IndexTheSpans"
        Effect = "Allow"
        Action = ["logs:DescribeIndexPolicies", "logs:PutIndexPolicy"]
        Resource = [
          "arn:aws:logs:${var.aws_region}:${data.aws_caller_identity.current.account_id}:log-group:aws/spans",
          "arn:aws:logs:${var.aws_region}:${data.aws_caller_identity.current.account_id}:log-group:aws/spans:*",
          "arn:aws:logs:${var.aws_region}:${data.aws_caller_identity.current.account_id}:log-group:${local.runtime_log_group}",
          "arn:aws:logs:${var.aws_region}:${data.aws_caller_identity.current.account_id}:log-group:${local.runtime_log_group}:*",
        ]
      },
      {
        Sid      = "TheJudgeModelThroughItsProfile"
        Effect   = "Allow"
        Action   = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
        Resource = local.judge_profile_arn
      },
      {
        Sid      = "TheJudgeModelItself"
        Effect   = "Allow"
        Action   = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
        Resource = data.aws_bedrock_inference_profile.judge.models[*].model_arn
        Condition = {
          StringEquals = {
            "bedrock:InferenceProfileArn" = local.judge_profile_arn
          }
        }
      },
      {
        # Scoring only invokes it. GetFunction is here because the service
        # checks the role for both before it accepts the configuration.
        Sid      = "TheFiguresCheck"
        Effect   = "Allow"
        Action   = ["lambda:InvokeFunction", "lambda:GetFunction"]
        Resource = aws_lambda_function.figures.arn
      }
    ]
  })
}

# Every session, since a demo has few. The docs' default is a tenth. A
# session is scored once it has been idle for the timeout.
resource "aws_bedrockagentcore_online_evaluation_config" "live" {
  online_evaluation_config_name = local.online_name
  description                   = "Scores live sessions of the order agent"
  enable_on_create              = true
  evaluation_execution_role_arn = aws_iam_role.evaluations.arn

  data_source_config {
    cloudwatch_logs {
      log_group_names = [local.runtime_log_group]
      service_names   = ["${local.runtime_name}.DEFAULT"]
    }
  }

  evaluator {
    evaluator_id = "Builtin.Helpfulness"
  }

  evaluator {
    evaluator_id = aws_bedrockagentcore_evaluator.judge.evaluator_id
  }

  evaluator {
    evaluator_id = aws_bedrockagentcore_evaluator.figures.evaluator_id
  }

  rule {
    sampling_config {
      sampling_percentage = 100
    }

    session_config {
      session_timeout_minutes = 5
    }
  }

  tags = {
    Project = "demos"
    Demo    = local.demo_slug
  }

  # The runtime's group has to carry the demo key before anything reads it,
  # and the role's policy has to exist before the service assumes the role.
  depends_on = [null_resource.runtime_log_group, aws_iam_role_policy.evaluations]
}

# The service creates the group its scores go to, named after the
# configuration's id, with no expiry and no customer key. A score carries
# the evaluator's explanation, which can quote the session it read. This
# gives the group the demo key and the same week as the others, and removes
# it with the stack.
resource "null_resource" "results_log_group" {
  triggers = {
    region    = var.aws_region
    log_group = "/aws/bedrock-agentcore/evaluations/results/${aws_bedrockagentcore_online_evaluation_config.live.online_evaluation_config_id}"
    key       = aws_kms_key.demo.arn
  }
  provisioner "local-exec" {
    interpreter = ["bash", "-c"]
    command     = <<-EOT
      set -euo pipefail
      aws logs put-retention-policy --region ${self.triggers.region} \
        --log-group-name "${self.triggers.log_group}" --retention-in-days 7
      aws logs associate-kms-key --region ${self.triggers.region} \
        --log-group-name "${self.triggers.log_group}" --kms-key-id "${self.triggers.key}"
    EOT
  }
  provisioner "local-exec" {
    when        = destroy
    interpreter = ["bash", "-c"]
    command     = "aws logs delete-log-group --region ${self.triggers.region} --log-group-name '${self.triggers.log_group}'"
  }
}
