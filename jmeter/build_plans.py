#!/usr/bin/env python3
"""
Lab 2, Part 5: writes the five JMeter test plans in jmeter/plans/ (login, job_search, apply, event, assistant).

    python3 jmeter/build_plans.py

The .jmx files are committed; this script only exists so the five plans stay consistent (same defaults, same
structure) and can be regenerated after a change. Open any plan in the JMeter GUI to look at it.

Every plan has the same shape, and every value that changes between runs is a JMeter property (-J on the
command line), so one plan serves every concurrency level:

    Thread Group "students"   users=${__P(users)}, ramp-up=${__P(rampup)}, 1 iteration per thread
      HTTP Cookie Manager     each thread is one browser: it keeps its own p05_session cookie
      CSV Data Set            one row per thread (jmeter/data/<plan>.csv, written by make_data.py)
      setup_login             (not in the login plan) logs the thread in once; reported separately
      Loop "loop"             ${__P(loops)} times: the measured request(s); ${__jm__loop__idx} is 0, 1, 2 ...
    Summary Report            for the GUI; the non-GUI runs write the .jtl given with -l

Properties: host, port, protocol, users, rampup, loops, data_dir, timeout_ms.
"""
from pathlib import Path
from xml.sax.saxutils import escape

PLANS = Path(__file__).resolve().parent / "plans"


def prop(name, kind, value):
    return f'<{kind}Prop name="{name}">{escape(str(value))}</{kind}Prop>'


def header_json():
    return """<HeaderManager guiclass="HeaderPanel" testclass="HeaderManager" testname="JSON body">
  <collectionProp name="HeaderManager.headers">
    <elementProp name="" elementType="Header">
      <stringProp name="Header.name">Content-Type</stringProp>
      <stringProp name="Header.value">application/json</stringProp>
    </elementProp>
  </collectionProp>
</HeaderManager>
<hashTree/>"""


def assert_code(code):
    return f"""<ResponseAssertion guiclass="AssertionGui" testclass="ResponseAssertion" testname="status {code}">
  <collectionProp name="Asserion.test_strings">
    <stringProp name="{code}">{code}</stringProp>
  </collectionProp>
  <stringProp name="Assertion.custom_message">expected HTTP {code}</stringProp>
  <stringProp name="Assertion.test_field">Assertion.response_code</stringProp>
  <boolProp name="Assertion.assume_success">false</boolProp>
  <intProp name="Assertion.test_type">8</intProp>
</ResponseAssertion>
<hashTree/>"""


def assert_not_contains(name, texts):
    # test_type 20 = SUBSTRING (16) + NOT (4): fails if the body contains any of these texts
    strings = "\n".join(f'    <stringProp name="{i}">{escape(t)}</stringProp>' for i, t in enumerate(texts))
    return f"""<ResponseAssertion guiclass="AssertionGui" testclass="ResponseAssertion" testname="{escape(name)}">
  <collectionProp name="Asserion.test_strings">
{strings}
  </collectionProp>
  <stringProp name="Assertion.custom_message">{escape(name)}</stringProp>
  <stringProp name="Assertion.test_field">Assertion.response_data</stringProp>
  <boolProp name="Assertion.assume_success">false</boolProp>
  <intProp name="Assertion.test_type">20</intProp>
</ResponseAssertion>
<hashTree/>"""


def arg(name, value, encode=True):
    return f"""      <elementProp name="{escape(name)}" elementType="HTTPArgument">
        <boolProp name="HTTPArgument.always_encode">{str(encode).lower()}</boolProp>
        <stringProp name="Argument.name">{escape(name)}</stringProp>
        <stringProp name="Argument.value">{escape(value)}</stringProp>
        <stringProp name="Argument.metadata">=</stringProp>
        <boolProp name="HTTPArgument.use_equals">true</boolProp>
      </elementProp>"""


def sampler(label, method, path, *, body=None, query=None, upload=None, children=""):
    """One HTTP request. body: a raw JSON string; query: list of (name, value); upload: (param, file, mime)."""
    if body is not None:
        args = f"""<boolProp name="HTTPSampler.postBodyRaw">true</boolProp>
  <elementProp name="HTTPsampler.Arguments" elementType="Arguments">
    <collectionProp name="Arguments.arguments">
      <elementProp name="" elementType="HTTPArgument">
        <boolProp name="HTTPArgument.always_encode">false</boolProp>
        <stringProp name="Argument.value">{escape(body)}</stringProp>
        <stringProp name="Argument.metadata">=</stringProp>
      </elementProp>
    </collectionProp>
  </elementProp>"""
    else:
        items = "\n".join(arg(n, v) for n, v in (query or []))
        args = f"""<elementProp name="HTTPsampler.Arguments" elementType="Arguments" guiclass="HTTPArgumentsPanel" testclass="Arguments" testname="User Defined Variables">
    <collectionProp name="Arguments.arguments">
{items}
    </collectionProp>
  </elementProp>"""
    files = ""
    if upload:
        param, path_value, mime = upload
        files = f"""
  <boolProp name="HTTPSampler.DO_MULTIPART_POST">true</boolProp>
  <elementProp name="HTTPsampler.Files" elementType="HTTPFileArgs">
    <collectionProp name="HTTPFileArgs.files">
      <elementProp name="{escape(path_value)}" elementType="HTTPFileArg">
        <stringProp name="File.path">{escape(path_value)}</stringProp>
        <stringProp name="File.paramname">{param}</stringProp>
        <stringProp name="File.mimetype">{mime}</stringProp>
      </elementProp>
    </collectionProp>
  </elementProp>"""
    return f"""<HTTPSamplerProxy guiclass="HttpTestSampleGui" testclass="HTTPSamplerProxy" testname="{label}">
  {args}{files}
  <stringProp name="HTTPSampler.path">{escape(path)}</stringProp>
  <stringProp name="HTTPSampler.method">{method}</stringProp>
  <boolProp name="HTTPSampler.follow_redirects">true</boolProp>
  <boolProp name="HTTPSampler.auto_redirects">false</boolProp>
  <boolProp name="HTTPSampler.use_keepalive">true</boolProp>
</HTTPSamplerProxy>
<hashTree>
{children}
</hashTree>"""


LOGIN_BODY = '{"email":"${email}","password":"${password}"}'


def login(label):
    return sampler(label, "POST", "/api/auth/student/login", body=LOGIN_BODY,
                   children=header_json() + "\n" + assert_code(200))


def loop_var(prefix):
    """The CSV column for this loop iteration: q0, q1, ... (${__jm__loop__idx} counts from 0)."""
    return "${__V(" + prefix + "${__jm__loop__idx})}"


SUMMARY_REPORT = """<ResultCollector guiclass="SummaryReport" testclass="ResultCollector" testname="Summary Report">
  <boolProp name="ResultCollector.error_logging">false</boolProp>
  <objProp>
    <name>saveConfig</name>
    <value class="SampleSaveConfiguration">
      <time>true</time><latency>true</latency><timestamp>true</timestamp><success>true</success><label>true</label>
      <code>true</code><message>true</message><threadName>true</threadName><dataType>true</dataType>
      <encoding>false</encoding><assertions>true</assertions><subresults>true</subresults><responseData>false</responseData>
      <samplerData>false</samplerData><xml>false</xml><fieldNames>true</fieldNames><responseHeaders>false</responseHeaders>
      <requestHeaders>false</requestHeaders><responseDataOnError>false</responseDataOnError>
      <saveAssertionResultsFailureMessage>true</saveAssertionResultsFailureMessage><assertionsResultsToSave>0</assertionsResultsToSave>
      <bytes>true</bytes><sentBytes>true</sentBytes><url>true</url><threadCounts>true</threadCounts><idleTime>true</idleTime>
      <connectTime>true</connectTime>
    </value>
  </objProp>
  <stringProp name="filename"></stringProp>
</ResultCollector>
<hashTree/>"""


def plan(name, description, csv_name, setup, loop_body, default_loops, timeout_ms):
    setup_xml = login("setup_login") if setup else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Generated by jmeter/build_plans.py. {escape(description)} -->
<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">
<hashTree>
<TestPlan guiclass="TestPlanGui" testclass="TestPlan" testname="p05 {name}">
  <stringProp name="TestPlan.comments">{escape(description)}</stringProp>
  <boolProp name="TestPlan.functional_mode">false</boolProp>
  <boolProp name="TestPlan.serialize_threadgroups">false</boolProp>
  <elementProp name="TestPlan.user_defined_variables" elementType="Arguments" guiclass="ArgumentsPanel" testclass="Arguments" testname="User Defined Variables">
    <collectionProp name="Arguments.arguments"/>
  </elementProp>
</TestPlan>
<hashTree>
<ConfigTestElement guiclass="HttpDefaultsGui" testclass="ConfigTestElement" testname="HTTP Request Defaults (the gateway)">
  <elementProp name="HTTPsampler.Arguments" elementType="Arguments" guiclass="HTTPArgumentsPanel" testclass="Arguments" testname="User Defined Variables">
    <collectionProp name="Arguments.arguments"/>
  </elementProp>
  <stringProp name="HTTPSampler.protocol">${{__P(protocol,http)}}</stringProp>
  <stringProp name="HTTPSampler.domain">${{__P(host,localhost)}}</stringProp>
  <stringProp name="HTTPSampler.port">${{__P(port,9050)}}</stringProp>
  <stringProp name="HTTPSampler.connect_timeout">10000</stringProp>
  <stringProp name="HTTPSampler.response_timeout">${{__P(timeout_ms,{timeout_ms})}}</stringProp>
  <stringProp name="HTTPSampler.implementation">HttpClient4</stringProp>
</ConfigTestElement>
<hashTree/>
<ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="students">
  <stringProp name="ThreadGroup.on_sample_error">continue</stringProp>
  <elementProp name="ThreadGroup.main_controller" elementType="LoopController" guiclass="LoopControlPanel" testclass="LoopController" testname="Loop Controller">
    <stringProp name="LoopController.loops">1</stringProp>
    <boolProp name="LoopController.continue_forever">false</boolProp>
  </elementProp>
  <stringProp name="ThreadGroup.num_threads">${{__P(users,10)}}</stringProp>
  <stringProp name="ThreadGroup.ramp_time">${{__P(rampup,10)}}</stringProp>
  <boolProp name="ThreadGroup.delayedStart">false</boolProp>
  <boolProp name="ThreadGroup.scheduler">false</boolProp>
  <stringProp name="ThreadGroup.duration"></stringProp>
  <stringProp name="ThreadGroup.delay"></stringProp>
  <boolProp name="ThreadGroup.same_user_on_next_iteration">true</boolProp>
</ThreadGroup>
<hashTree>
<CookieManager guiclass="CookiePanel" testclass="CookieManager" testname="HTTP Cookie Manager (one session per thread)">
  <collectionProp name="CookieManager.cookies"/>
  <boolProp name="CookieManager.clearEachIteration">false</boolProp>
  <boolProp name="CookieManager.controlledByThreadGroup">false</boolProp>
</CookieManager>
<hashTree/>
<CSVDataSet guiclass="TestBeanGUI" testclass="CSVDataSet" testname="{csv_name} (one row per thread; header = variable names)">
  <stringProp name="filename">${{__P(data_dir,../data)}}/{csv_name}</stringProp>
  <stringProp name="fileEncoding">UTF-8</stringProp>
  <stringProp name="variableNames"></stringProp>
  <boolProp name="ignoreFirstLine">false</boolProp>
  <stringProp name="delimiter">,</stringProp>
  <boolProp name="quotedData">false</boolProp>
  <boolProp name="recycle">true</boolProp>
  <boolProp name="stopThread">false</boolProp>
  <stringProp name="shareMode">shareMode.all</stringProp>
</CSVDataSet>
<hashTree/>
{setup_xml}
<LoopController guiclass="LoopControlPanel" testclass="LoopController" testname="loop">
  <stringProp name="LoopController.loops">${{__P(loops,{default_loops})}}</stringProp>
  <boolProp name="LoopController.continue_forever">true</boolProp>
</LoopController>
<hashTree>
{loop_body}
</hashTree>
</hashTree>
{SUMMARY_REPORT}
</hashTree>
</hashTree>
</jmeterTestPlan>
"""


def main():
    PLANS.mkdir(parents=True, exist_ok=True)
    resume = "${__P(data_dir,../data)}/resume.pdf"
    plans = {
        "login": plan(
            "login", "Login: each iteration is a fresh POST /api/auth/student/login (bcrypt check, new session).",
            "login.csv", False, login("login"), 5, 60000),
        "job_search": plan(
            "job_search", "Job search: GET /api/jobs?q=...&city=... as a logged-in student.",
            "job_search.csv", True,
            sampler("job_search", "GET", "/api/jobs", query=[("q", loop_var("q")), ("city", loop_var("city"))],
                    children=assert_code(200)), 5, 60000),
        "apply": plan(
            "apply", "Application submission: POST /api/jobs/{id}/apply with a PDF resume (multipart). "
                     "The API answers 202 once the event is on Kafka; the application worker writes it.",
            "apply.csv", True,
            sampler("apply", "POST", "/api/jobs/" + loop_var("job") + "/apply", upload=("resume", resume, "application/pdf"),
                    children=assert_code(202)), 5, 60000),
        "event": plan(
            "event", "Event search (GET /api/events?city=...) and registration (POST /api/events/{id}/register, "
                     "202 once the event is on Kafka; the event worker writes it).",
            "event.csv", True,
            sampler("event_search", "GET", "/api/events", query=[("city", loop_var("city"))], children=assert_code(200))
            + "\n" + sampler("event_register", "POST", "/api/events/" + loop_var("ev") + "/register",
                             children=assert_code(202)), 5, 60000),
        "assistant": plan(
            "assistant", "Assistant chat: POST /api/assistant/chat with a question that needs a tool call. "
                         "A reply that reports a timeout or an unavailable model counts as an error.",
            "assistant.csv", True,
            sampler("assistant_chat", "POST", "/api/assistant/chat", body='{"message":"' + loop_var("m") + '"}',
                    children=header_json() + "\n" + assert_code(200) + "\n" + assert_not_contains(
                        "not a timeout or model-unavailable reply",
                        ["that took too long", "assistant is unavailable right now"])), 2, 200000),
    }
    for name, xml in plans.items():
        (PLANS / f"{name}.jmx").write_text(xml, encoding="utf-8")
        print(f"wrote jmeter/plans/{name}.jmx")


if __name__ == "__main__":
    main()
