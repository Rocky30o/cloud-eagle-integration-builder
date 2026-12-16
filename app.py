
import json
from pathlib import Path

import streamlit as st

from core.doc_fetcher import fetch_docs
from core.analyzer import analyze_docs
from core.code_generator import generate_integration, save_integration
from core.security_checker import check_file
from core.sandbox import run_sandbox


# ==========================================
# CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="CloudEagle | AI Integration Builder",
    page_icon="⚡",
    layout="wide"
)

OUTPUT = Path("generated")
OUTPUT.mkdir(exist_ok=True)

# ==========================================
# SESSION STATE
# ==========================================

defaults = {
    "analysis": None,
    "code": None,
    "security": None,
    "sandbox": None,
    "requirements": "",
    "approved": False,
    "api_name": "Calendly"
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ==========================================
# CUSTOM DESIGN
# ==========================================

st.markdown("""
<style>
.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
}
.main-title {
    font-size: 30px;
    font-weight: 700;
}
.subtitle {
    color: #9CA3AF;
    font-size: 14px;
}
div[data-testid="stMetric"] {
    background: rgba(128,128,128,0.07);
    padding: 16px;
    border-radius: 12px;
    border: 1px solid rgba(128,128,128,0.15);
}
</style>
""", unsafe_allow_html=True)


# ==========================================
# SIDEBAR NAVIGATION
# ==========================================

st.sidebar.markdown("# ⚡ CloudEagle")
st.sidebar.caption("AI Integration Builder")
st.sidebar.divider()

page = st.sidebar.radio(
    "WORKSPACE",
    [
        "Dashboard",
        "Create Integration",
        "Code Preview",
        "Security & Testing",
        "Sandbox Testing",
        "Deployment Review"
    ]
)

st.sidebar.divider()
st.sidebar.caption("Powered by Gemini AI")

if st.sidebar.button("Reset Current Workflow"):
    for key, value in defaults.items():
        st.session_state[key] = value
    st.rerun()


# ==========================================
# DASHBOARD
# ==========================================

if page == "Dashboard":

    st.markdown(
        '<div class="main-title">AI Integration Builder</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="subtitle">Generate, validate and review SaaS integrations using AI.</div>',
        unsafe_allow_html=True
    )

    st.write("")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "API Analysis",
        "Completed" if st.session_state.analysis else "Pending"
    )

    col2.metric(
        "Code Generation",
        "Completed" if st.session_state.code else "Pending"
    )

    col3.metric(
        "Security",
        "Passed" if (
            st.session_state.security
            and st.session_state.security["passed"]
        ) else "Pending"
    )

    st.divider()

    st.subheader("Integration Workflow")

    steps = [
        ("01", "Documentation Analysis", bool(st.session_state.analysis)),
        ("02", "AI Code Generation", bool(st.session_state.code)),
        ("03", "Security Validation", bool(st.session_state.security)),
        ("04", "Sandbox Testing", bool(st.session_state.sandbox)),
        ("05", "Deployment Review", st.session_state.approved)
    ]

    for number, name, completed in steps:
        status = "Completed" if completed else "Pending"
        icon = "🟢" if completed else "⚪"
        st.write(f"{icon} **{number} — {name}** · {status}")

    st.divider()

    st.info(
        "Start by selecting Create Integration from the sidebar."
    )


# ==========================================
# CREATE INTEGRATION
# ==========================================

elif page == "Create Integration":

    st.title("Create New Integration")

    st.write(
        "Provide API documentation and describe what you want to retrieve."
    )

    api_name = st.text_input(
        "Application Name",
        value="Calendly"
    )

    api_url = st.text_input(
        "API Documentation URL",
        value="https://developer.calendly.com/api-docs/4b402d5ab3edd-calendly-developer"
    )

    uploaded = st.file_uploader(
        "Or upload documentation text",
        type=["txt", "md"]
    )

    requirements = st.text_area(
        "Integration Requirements",
        value=(
            "Retrieve organization information, organization memberships "
            "and scheduled events. Include pagination and error handling."
        ),
        height=120
    )

    if st.button("Generate Integration", type="primary"):

        if not api_name.strip() or not requirements.strip():
            st.error("Please enter the application name and requirements.")

        else:

            try:
                with st.spinner("Reading API documentation..."):

                    if uploaded is not None:
                        docs_text = uploaded.getvalue().decode(
                            "utf-8", errors="replace"
                        )

                        if not docs_text.strip():
                            st.error("Uploaded documentation is empty.")
                            st.stop()

                    else:
                        result = fetch_docs(api_url)

                        if not result["ok"]:
                            st.error(
                                result["warning"]
                                or "Could not retrieve documentation."
                            )
                            st.info(
                                "Try uploading the documentation as a text file."
                            )
                            st.stop()

                        docs_text = result["text"]

                with st.spinner("Gemini is analysing API documentation..."):

                    analysis = analyze_docs(
                        docs_text,
                        requirements
                    )

                st.session_state.analysis = analysis
                st.session_state.api_name = api_name
                st.session_state.requirements = requirements

                st.session_state.code = None
                st.session_state.security = None
                st.session_state.sandbox = None
                st.session_state.approved = False

                with open(
                    OUTPUT / "analysis.json",
                    "w",
                    encoding="utf-8"
                ) as file:
                    json.dump(analysis, file, indent=2)

                st.success("API documentation analysed successfully!")

                with st.spinner("Generating Python integration code..."):

                    code = generate_integration(
                        analysis,
                        requirements
                    )

                st.session_state.code = code

                save_integration(
                    code,
                    "generated/calendly_integration.py"
                )

                st.success("Python integration generated successfully!")

                st.subheader("API Analysis")
                st.json(analysis)

                st.subheader("Generated Code Preview")
                st.code(code, language="python")

                st.download_button(
                    "Download Integration Code",
                    data=code,
                    file_name="calendly_integration.py",
                    mime="text/x-python"
                )

            except Exception as error:
                st.error("Integration generation failed.")
                st.exception(error)


# ==========================================
# CODE PREVIEW
# ==========================================

elif page == "Code Preview":

    st.title("Generated Integration Code")

    code = st.session_state.code

    if code:

        st.success("Generated Python code is ready.")

        st.code(code, language="python")

        st.download_button(
            "Download Python Code",
            data=code,
            file_name="calendly_integration.py",
            mime="text/x-python"
        )

    else:
        st.info("Generate an integration first.")


# ==========================================
# SECURITY VALIDATION
# ==========================================

elif page == "Security & Testing":

    st.title("Security Validation")

    if not st.session_state.code:

        st.warning("Generate integration code first.")

    else:

        if st.button("Run Security Checks", type="primary"):

            try:
                save_integration(
                    st.session_state.code,
                    "generated/calendly_integration.py"
                )

                result = check_file(
                    "generated/calendly_integration.py"
                )

                st.session_state.security = result
                st.session_state.sandbox = None
                st.session_state.approved = False

            except Exception as error:
                st.error(str(error))

        result = st.session_state.security

        if result:

            if result["passed"]:
                st.success("Security validation passed.")
            else:
                st.error("Security issues detected.")

            for issue in result["issues"]:
                st.error(issue)

            for warning in result["warnings"]:
                st.warning(warning)

            if not result["issues"] and not result["warnings"]:
                st.write("No configured issues or warnings detected.")


# ==========================================
# SANDBOX TESTING
# ==========================================

elif page == "Sandbox Testing":

    st.title("Sandbox Validation")

    st.info(
        "This prototype performs static validation. "
        "It does not execute AI-generated code."
    )

    if not st.session_state.security:
        st.warning("Run security validation first.")

    elif not st.session_state.security["passed"]:
        st.error("Resolve security issues before sandbox validation.")

    else:

        if st.button("Run Sandbox Tests", type="primary"):

            result = run_sandbox(
                "generated/calendly_integration.py"
            )

            st.session_state.sandbox = result
            st.session_state.approved = False

            with open(
                OUTPUT / "sandbox_report.json",
                "w",
                encoding="utf-8"
            ) as file:
                json.dump(result, file, indent=2)

        result = st.session_state.sandbox

        if result:

            st.subheader("Test Results")

            col1, col2, col3 = st.columns(3)

            col1.metric("Syntax", result["syntax"])
            col2.metric("Security", result["security"])
            col3.metric("Dependencies", result["dependencies"])

            if result["passed"]:
                st.success("All configured validation checks passed.")
            else:
                st.error("Some validation checks failed.")

            for detail in result["details"]:
                st.write("•", detail)


# ==========================================
# DEPLOYMENT REVIEW
# ==========================================

elif page == "Deployment Review":

    st.title("Deployment Review")

    st.write(
        "Review the generated integration and validation results."
    )

    security = st.session_state.security
    sandbox = st.session_state.sandbox

    if not st.session_state.code:

        st.warning("No generated integration available.")

    elif not security or not security["passed"]:

        st.warning("Complete successful security validation first.")

    elif not sandbox or not sandbox["passed"]:

        st.warning("Complete successful sandbox validation first.")

    else:

        st.success("Integration is ready for human review.")

        st.write("**Application:**", st.session_state.api_name)
        st.write("**Code Generation:** Completed")
        st.write("**Security Validation:** Passed")
        st.write("**Sandbox Validation:** Passed")

        st.warning(
            "Production deployment is not connected in this prototype. "
            "This approval records a demonstration review only."
        )

        confirmation = st.checkbox(
            "I have reviewed the integration and approve this demo workflow."
        )

        if st.button("Approve Integration", type="primary"):

            if confirmation:
                st.session_state.approved = True
                st.success("Human review approval recorded.")
            else:
                st.error("Please confirm your review.")

        if st.session_state.approved:
            st.success("Demo approval completed.")
