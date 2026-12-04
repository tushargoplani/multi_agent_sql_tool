# Validation Report

**Result:** ✅ PASSED
**Final iteration:** 2
**Summary:** Validation PASSED: 0 error(s), 1 warning(s), 0 info note(s).

## Rule-Based Issues

### [WARNING] `ADDRESS.CITY → npsp__Address__c.npsp__MailingCity__c`
- **Issue:** Source VARCHAR(100) may truncate to target Text(40) for long city names.
- **Suggestion:** Add: LEFT(CITY, 40) in the SELECT clause.

## LLM Review

No additional issues found.