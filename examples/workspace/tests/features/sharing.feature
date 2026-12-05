@REQ-5
Feature: Read-only share links

  Scenario: An outside viewer opens a shared report
    Given a report shared with a read-only link
    When someone outside the workspace opens the link
    Then they see the report without edit controls

  Scenario: A share link expires after 30 days
    Given a share link created 31 days ago
    When someone opens the link
    Then they see "This link has expired"
