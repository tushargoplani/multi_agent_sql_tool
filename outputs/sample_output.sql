-- Migration: Raiser's Edge → Salesforce NPSC

-- Insert into Contact
INSERT INTO Contact (Legacy_Constituent_ID__c, FirstName, LastName, Email, Phone, CreatedDate)
SELECT 
  CAST(CONSTIT_ID AS VARCHAR(20)), -- Store RE ID for traceability
  TRIM(FIRST_NAME), -- Direct map with trim
  TRIM(LAST_NAME), -- Required in both systems
  LOWER(TRIM(EMAIL)), -- Normalize to lowercase
  REGEXP_REPLACE(PHONE, '[^0-9]', ''), -- Strip non-numeric chars
  DATE_ADDED -- Direct map
FROM CONSTITUENT;

-- Insert into Opportunity
INSERT INTO Opportunity (Legacy_Gift_ID__c, Amount, CloseDate, Type, CampaignId, Description, StageName)
SELECT 
  CAST(GIFT_ID AS VARCHAR(20)), -- Store RE ID for traceability
  GIFT_AMOUNT, -- Currency transformation handled by Salesforce
  GIFT_DATE, -- Direct map
  COALESCE(GIFT_TYPE, 'Unknown'), -- Handle nulls
  LOOKUP_CAMPAIGN(CAMPAIGN_CODE), -- Requires campaign lookup
  NOTES, -- Direct map
  'Prospecting' -- Default StageName for all opportunities
FROM GIFT;

-- Insert into npsp__Address__c
INSERT INTO npsp__Address__c (npsp__MailingStreet__c, npsp__MailingCity__c, npsp__MailingState__c, npsp__MailingPostalCode__c, npsp__Default_Address__c)
SELECT 
  ADDR_LINE1, -- Direct map
  LEFT(CITY, 40), -- Potential truncation: 100 -> 40 chars
  STATE_CODE, -- Source is 2-char code; target allows full name
  ZIP, -- Direct map
  CASE WHEN IS_PRIMARY = 1 THEN TRUE ELSE FALSE END -- BIT to Boolean conversion required
FROM ADDRESS;