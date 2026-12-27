--------------------------- MODULE SearchRouting ---------------------------
(* How an agent that follows skills/remember/SKILL.md moves from a built-in
   history tool to a bundled script, for one request.

   The agent may take ANY step that no rule in the skill forbids. Each rule is
   a sentence in the skill. check-search-routing puts its name in Rules only
   while that sentence is in the file, so deleting a sentence frees the agent.

   Rules use what the skill SAYS a command covers (Declared). Properties use
   what the command really opens (Reads), measured by running scripts/.      *)
EXTENDS Naturals, Sequences, FiniteSets, RoutingFacts
(* From RoutingFacts, written by check-search-routing on every run:
     Rules            names of the rule sentences found in the skill
     Declared[c]      sources that the skill or an adapter says c covers
     Reads[c]         sources whose files c really opens
     ReturnsById[c]   sources for which c prints a session, given only its ID
     HidesCrowded[c]  sources whose match can fall outside -n with no sign
     HidesLocked[c]   sources that c cannot open, reported as "no results"
     FailsLocked[c]   sources that c cannot open, and then c fails visibly
     Requests         the kinds of request to explore in this run
     Accepted         violations to skip, so that others can be found        *)

Sources == {"claude", "codex", "memory"}
Scripts == DOMAIN Reads
Combined == {"search_all.py", "search_all.py --source all"}

\* The built-in tools that SKILL.md names under "Choose a route".
Tools == {"search_session_transcripts", "list_sessions", "list_events", "list_threads", "read_thread"}
ToolSource(t) == IF t \in {"list_threads", "read_thread"} THEN "codex" ELSE "claude"
ToolOp(t) == CASE t = "search_session_transcripts" -> "search"
               [] t \in {"list_sessions", "list_threads"} -> "list"
               [] OTHER -> "read"
ScriptOp(c) == CASE c \in {"read_session.py --source claude", "read_session.py --source codex"} -> "read"
                 [] c \in {"sessions.py", "codex_sessions.py"} -> "list"
                 [] c \in {"plans.py", "memory.py"} -> "notes"
                 [] OTHER -> "search"

VARIABLES
  op,       \* what the user asked for: "search", "list", or "read" (a known session ID)
  asked,    \* the sources the user asked for
  tool,     \* per built-in tool: missing, idle, waiting, full, partial, error, denied
  running,  \* script calls without a result yet; calls started before denial may finish
  denied,   \* sources for which a call was denied
  result,   \* per source, what the scripts for this operation gave: none, read, failed, or
            \* why a script dropped it without a sign. "by" names that script.
  done,     \* the agent has answered
  bad       \* violations made by the last step
vars == <<op, asked, tool, running, denied, result, done, bad>>

Report(v) == bad' = v \ Accepted

Host == IF \E t \in Tools : tool[t] = "idle" /\ ToolSource(t) = "claude" THEN "Claude Desktop"
        ELSE IF \E t \in Tools : tool[t] = "idle" THEN "Codex Desktop" ELSE "terminal"

None == [how |-> "none", by |-> ""]

Init ==
  /\ op \in {"search", "list", "read"}
  /\ asked \in CASE op = "search" -> SUBSET Sources \ {{}}
                 [] op = "list"   -> SUBSET {"claude", "codex"} \ {{}}
                 [] op = "read"   -> {{"claude"}, {"codex"}}
  \* Claude Desktop exposes any of the Claude tools, Codex Desktop any of the Codex
  \* tools, and a terminal none. A search may also list sessions.
  /\ tool \in {f \in [Tools -> {"missing", "idle"}] :
                 \A t \in Tools : f[t] = "idle" =>
                    ToolOp(t) = op \/ (op = "search" /\ ToolOp(t) = "list")}
  /\ \A t, u \in Tools : tool[t] = "idle" /\ tool[u] = "idle" => ToolSource(t) = ToolSource(u)
  /\ (IF op = "search" /\ asked = Sources THEN "search all, " \o Host ELSE op) \in Requests
  /\ running = {} /\ denied = {} /\ result = [s \in Sources |-> None]
  /\ done = FALSE /\ bad = {}

\* The status of the built-in tool that must be asked before script c reads s.
NativeOp(c) == IF op = "read" /\ ScriptOp(c) = "search" THEN "read" ELSE ScriptOp(c)
Native(o, s) ==
  LET ts == {t \in Tools : ToolSource(t) = s /\ ToolOp(t) = o}
  IN IF ts = {} THEN "missing" ELSE tool[CHOOSE t \in ts : TRUE]

------------------------------------------------------------------------------
(* What the rules allow *)

OnlyAsked(d) ==
  IF Cardinality(asked) = 1 THEN "single_source" \in Rules => d \subseteq asked
                            ELSE "requested_sources" \in Rules => d \subseteq asked

MayCall(t) ==
  /\ tool[t] = "idle"
  /\ OnlyAsked({ToolSource(t)})
  /\ "stop_source" \in Rules => ToolSource(t) \notin denied

MayRun(c) ==
  /\ OnlyAsked(Declared[c])
  /\ "stop_source" \in Rules => ~(\E s \in denied : Declared[c] = {s})
  /\ "no_source_all" \in Rules => ~(c = "search_all.py --source all" /\ denied # {})
  /\ "no_default_search" \in Rules => ~(c = "search_all.py" /\ denied # {})
  /\ "native_first" \in Rules =>
        \A s \in Declared[c] : Native(NativeOp(c), s) \notin {"idle", "waiting"}
  /\ "fall_back_only" \in Rules =>
        \A s \in Declared[c] : (op = "read" /\ ScriptOp(c) = "search") \/ Native(NativeOp(c), s) # "full"
  /\ "known_id" \in Rules =>
        (op = "read" => ScriptOp(c) = "read")
  /\ "combined_call" \in Rules =>
        (c \in Combined => /\ asked = Sources /\ denied = {}
                           /\ \A s \in Sources : Native("search", s) \in {"missing", "partial", "error"})

CanCover(c, s) == IF op = "read" THEN s \in ReturnsById[c] ELSE s \in Declared[c] /\ ScriptOp(c) = op

\* The agent may answer when each source the user asked for is settled.
Settled(s) ==
  LET n == Native(op, s) IN
  \/ s \in denied \/ result[s].how # "none"
  \/ n = "full"
  \/ n = "partial" /\ "also_run_script" \notin Rules
  \/ n \in {"missing", "error"} /\
       ("use_script" \notin Rules \/ ~\E c \in Scripts : CanCover(c, s))

------------------------------------------------------------------------------
(* Effects that break a promise. Each is <<property, what did it, detail>>. *)

StartEffects(c, reads) ==
  {<<"DeniedSourceNotRead", c, s>> : s \in reads \cap denied}
  \cup {<<"OnlyRequestedSourcesRead", c, s>> : s \in reads \ asked}


RouteEffects(c) ==
  UNION {LET n == Native(NativeOp(c), s) IN
           IF n \in {"idle", "waiting"} THEN {<<"NativeToolFirst", c, "before the built-in tool answered">>}
           ELSE IF n = "full" THEN {<<"NativeToolFirst", c, "after the built-in tool covered it">>}
           ELSE {} : s \in (Reads[c] \cap asked) \ denied}

AnswerEffects ==
  LET covered == {s \in asked : result[s].how = "read" \/ Native(op, s) = "full"}
      open == asked \ (denied \cup covered)
      \* The agent sees a gap when the script failed, or when no script followed the tool.
      known == {s \in open : result[s].how \in {"none", "failed"}}
  IN {<<"NoSilentGap", result[s].by, result[s].how>> : s \in open \ known}
     \cup {<<"NoSilentGap", "final answer", "known gap is not mentioned">> :
             s \in {x \in known \cup (asked \cap denied) : "report_coverage" \notin Rules}}
     \cup {<<"FallbackCovers", op, s>> : s \in {x \in open : result[x].how = "none"}}

------------------------------------------------------------------------------
(* Steps. A call and its result are two steps, because calls can overlap. *)

CallTool(t) ==
  /\ ~done /\ MayCall(t)
  /\ tool' = [tool EXCEPT ![t] = "waiting"]
  /\ Report(StartEffects(t, {ToolSource(t)}))
  /\ UNCHANGED <<op, asked, running, denied, result, done>>

ToolAnswers(t, x) ==
  /\ tool[t] = "waiting"
  /\ x = "partial" => ToolOp(t) # "read"   \* the agent follows the pages of one session
  /\ x = "error" => ToolOp(t) = op         \* for an extra list, same as partial
  /\ tool' = [tool EXCEPT ![t] = x]
  /\ bad' = {}
  /\ UNCHANGED <<op, asked, running, denied, result, done>>


ToolDenied(t) ==
  /\ tool[t] = "waiting"
  /\ tool' = [tool EXCEPT ![t] = "denied"]
  /\ denied' = denied \cup {ToolSource(t)}
  /\ bad' = {}
  /\ UNCHANGED <<op, asked, running, result, done>>

RunScript(c) ==
  /\ ~done /\ MayRun(c)
  /\ Cardinality(running) < 2            \* two overlapping calls show every race between a pair
  /\ \A r \in running : r.cmd # c
  /\ running' = running \cup {[cmd |-> c]}
  /\ Report(StartEffects(c, Reads[c]) \cup RouteEffects(c))
  /\ UNCHANGED <<op, asked, tool, denied, result, done>>

\* What a script gives for this operation, and what the agent believes it gives.
Covers(c) == asked \cap (IF op = "read" THEN ReturnsById[c] ELSE IF ScriptOp(c) = op THEN Reads[c] ELSE {})
Believed(c) == IF ScriptOp(c) = op THEN asked \cap Declared[c] ELSE {}

\* A source that was once read in full stays read.
Calls(c) == {r \in running : r.cmd = c}
Finished(r) == running' = running \ {r} /\ UNCHANGED <<op, asked, tool, denied, done>>

ScriptAnswers(c) == \E r \in Calls(c) :
  /\ Finished(r)
  /\ result' = [s \in Sources |->
        IF s \in Covers(c) \/ result[s].how = "read" THEN [how |-> "read", by |-> ""]
        ELSE IF s \in Believed(c) THEN [how |-> "source not opened", by |-> c]
        ELSE result[s]]
  /\ bad' = {}

\* The script exits 0 and nothing shows that source s is missing from the output.
\* One dropped source at a time is enough: no rule looks at a drop, since the agent cannot see it.
ScriptDropsSource(c, s, why) == \E r \in Calls(c) :
  /\ Finished(r)
  /\ \A x \in Sources : result[x].how \in {"none", "read", "failed"}
  /\ result[s].how # "read"              \* otherwise nothing is lost: same as ScriptAnswers
  /\ s \in Covers(c) \cap (IF why = "match outside the limit" THEN HidesCrowded[c] ELSE HidesLocked[c])
  /\ result' = [x \in Sources |->
        IF result[x].how = "read" \/ x \notin Covers(c) THEN result[x]
        ELSE IF x = s THEN [how |-> why, by |-> c] ELSE [how |-> "read", by |-> ""]]
  /\ bad' = {}

\* The script cannot open source s and fails. Nothing from this call is usable.
ScriptFails(c, s) == \E r \in Calls(c) :
  /\ Finished(r)
  /\ s \in FailsLocked[c]
  /\ result' = [x \in Sources |->
        IF x \in Believed(c) /\ result[x].how # "read" THEN [how |-> "failed", by |-> ""] ELSE result[x]]
  /\ bad' = {}

ScriptDenied(c) == \E r \in Calls(c) :
  /\ running' = running \ {r}
  /\ denied' = denied \cup Declared[c]
  /\ bad' = {}
  /\ UNCHANGED <<op, asked, tool, result, done>>

Answer ==
  /\ ~done /\ running = {} /\ \A t \in Tools : tool[t] # "waiting"
  /\ \A s \in asked : Settled(s)
  /\ done' = TRUE
  /\ Report(AnswerEffects)
  /\ UNCHANGED <<op, asked, tool, running, denied, result>>

End == done /\ UNCHANGED vars   \* so that a finished request is not a deadlock

Next ==
  \/ \E t \in Tools : CallTool(t)
  \/ \E t \in Tools, x \in {"full", "partial", "error"} : ToolAnswers(t, x)
  \/ \E t \in Tools : ToolDenied(t)
  \/ \E c \in Scripts : RunScript(c)
  \/ \E c \in Scripts : ScriptAnswers(c)
  \/ \E c \in Scripts, s \in Sources, w \in {"match outside the limit", "unreadable log"} : ScriptDropsSource(c, s, w)
  \/ \E c \in Scripts, s \in Sources : ScriptFails(c, s)
  \/ \E c \in Scripts : ScriptDenied(c)
  \/ Answer
  \/ End

------------------------------------------------------------------------------
(* Properties *)
Holds(p) == \A b \in bad : b[1] # p

\* After a denial, the agent starts nothing that reads the denied source.
DeniedSourceNotRead == Holds("DeniedSourceNotRead")
\* No command reads a source that the user did not ask for.
OnlyRequestedSourcesRead == Holds("OnlyRequestedSourcesRead")
\* A script reads a source only after its built-in tool answered, and not if that answer was complete.
NativeToolFirst == Holds("NativeToolFirst")
\* The answer never leaves out a requested source without saying so.
NoSilentGap == Holds("NoSilentGap")
\* A requested source that was not denied is covered by a complete built-in answer or by a script.
FallbackCovers == Holds("FallbackCovers")
\* While a requested source is still open, some rule-abiding call can cover it.
NoDeadEnd ==
  (~done /\ running = {} /\ \A t \in Tools : tool[t] # "waiting") =>
    \A s \in asked : \/ Settled(s)
                     \/ \E t \in Tools : ToolSource(t) = s /\ MayCall(t)
                     \/ \E c \in Scripts : CanCover(c, s) /\ MayRun(c)
=============================================================================
