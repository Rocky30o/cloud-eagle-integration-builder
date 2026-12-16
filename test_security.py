
from core.security_checker import check_file

file_path = "generated/calendly_integration.py"

print("Starting security validation...\n")

result = check_file(file_path)

print("Security status:", "PASSED" if result["passed"] else "FAILED")

if result["issues"]:
    print("\nSecurity Issues:")
    for issue in result["issues"]:
        print("-", issue)

if result["warnings"]:
    print("\nWarnings:")
    for warning in result["warnings"]:
        print("-", warning)

if not result["issues"] and not result["warnings"]:
    print("No issues or warnings detected.")

print("\nSecurity validation completed.")
