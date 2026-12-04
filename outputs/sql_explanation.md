# Overview

This script is designed to move data from a system called Raiser's Edge to Salesforce NPSC. It involves transferring information about contacts, opportunities (referred to as gifts), and addresses. The script also includes some data cleaning and formatting to ensure compatibility between the two systems.

# Contact Migration

- **Data Moved**: 
  - Constituent ID, First Name, Last Name, Email, Phone, and Date Added.
- **Transformations**:
  - Constituent ID is converted to a text format for traceability.
  - First and Last Names are trimmed to remove any extra spaces.
  - Email addresses are converted to lowercase for consistency.
  - Phone numbers are cleaned to remove any non-numeric characters.

# Opportunity (Gift) Migration

- **Data Moved**:
  - Gift ID, Amount, Date, Type, Campaign Code, Notes, and Stage Name.
- **Transformations**:
  - Gift ID is converted to a text format for traceability.
  - If the Gift Type is missing, it defaults to 'Unknown'.
  - Campaign Code is converted using a lookup function to match Salesforce's system.
  - All opportunities are initially set to a stage called 'Prospecting'.

# Address Migration

- **Data Moved**:
  - Address Line 1, City, State Code, ZIP, and Primary Address Indicator.
- **Transformations**:
  - City names may be shortened from 100 characters to 40 characters.
  - State Code is directly mapped as it uses a 2-character code.
  - Primary Address Indicator is converted from a binary format to a true/false format.

# Data Transformations

- **BIT to Boolean**: The script converts binary indicators (0 or 1) into true/false values for primary addresses.
- **Type Casting**: Constituent and Gift IDs are changed to text format to ensure they can be tracked back to the original system.
- **String Manipulations**: Email addresses are standardized to lowercase, and phone numbers are stripped of any non-numeric characters to ensure they are stored consistently.

# Known Risks & Warnings

- **City Name Truncation**: There is a risk that city names longer than 40 characters will be cut off, as the target system only allows 40 characters while the source allows up to 100.

# Audit Notes

- **Traceability**: The script retains original IDs from Raiser's Edge by storing them in fields named `Legacy_Constituent_ID__c` and `Legacy_Gift_ID__c`. This allows for easy cross-referencing between the old and new systems.
- **Field Mapping**: Each field in the source system is mapped to a corresponding field in Salesforce, ensuring that all relevant data is transferred and can be traced back to its origin.