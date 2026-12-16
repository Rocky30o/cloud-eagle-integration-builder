import os
import logging
from typing import Optional, Dict, Any, Generator
import requests

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("CalendlyAPIClient")


class CalendlyAPIError(Exception):
    """Custom exception for Calendly API integration errors."""
    pass


class CalendlyAPIClient:
    """
    A clean, reusable integration client for the Calendly API,
    supporting Organization information, Organization Memberships,
    and Scheduled Events retrieval with keyset pagination and error handling.
    """

    def __init__(self, token: Optional[str] = None, timeout: int = 30) -> None:
        """
        Initializes the Calendly API client.

        Args:
            token: Optional API token. If not provided, it attempts to read
                   from the CALENDLY_API_TOKEN environment variable.
            timeout: Default request timeout in seconds.
        """
        self.base_url = "https://api.calendly.com"
        self.timeout = timeout

        api_token = token or os.getenv("CALENDLY_API_TOKEN")
        if not api_token:
            raise ValueError(
                "Calendly API token is missing. Provide it via argument or "
                "set the CALENDLY_API_TOKEN environment variable."
            )

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json"
        })

    def _request(self, method: str, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Internal helper method to execute HTTP requests with error handling and logging.
        """
        url = f"{self.base_url}{path}"
        logger.info("Executing %s request to %s", method, path)

        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                timeout=self.timeout
            )
            
            # Check for HTTP errors (including rate limit 429)
            if response.status_code == 429:
                raise CalendlyAPIError(
                    "Rate limit exceeded (HTTP 429 Too Many Requests)."
                )
            
            response.raise_for_status()
            
            # Return JSON if content exists
            if response.content:
                return response.json()
            return {}

        except requests.exceptions.HTTPError as http_err:
            logger.error("HTTP error occurred: %s - Response: %s", http_err, response.text)
            raise CalendlyAPIError(f"HTTP error occurred: {http_err}") from http_err
        except requests.exceptions.RequestException as req_err:
            logger.error("Request exception occurred: %s", req_err)
            raise CalendlyAPIError(f"Request failed: {req_err}") from req_err

    def get_organization(self, uuid: str) -> Dict[str, Any]:
        """
        Returns the details of a specified Organization.

        Args:
            uuid: The organization's unique identifier.
        """
        path = f"/organizations/{uuid}"
        return self._request("GET", path)

    def get_organization_membership(self, uuid: str) -> Dict[str, Any]:
        """
        Returns information about a user’s Organization Membership.

        Args:
            uuid: The organization membership's unique identifier.
        """
        path = f"/organization_memberships/{uuid}"
        return self._request("GET", path)

    def get_scheduled_events(
        self,
        user: Optional[str] = None,
        organization: Optional[str] = None,
        invitee_email: Optional[str] = None,
        status: Optional[str] = None,
        sort: Optional[str] = None,
        min_start_time: Optional[str] = None,
        max_start_time: Optional[str] = None,
        count: Optional[int] = None,
        group: Optional[str] = None,
        auto_paginate: bool = False
    ) -> Generator[Dict[str, Any], None, None]:
        """
        Returns a list of Events with keyset pagination support.

        Args:
            user: Return events scheduled with the user associated with this URI.
            organization: Return events scheduled with the organization associated with this URI.
            invitee_email: Return events scheduled with the invitee associated with this email address.
            status: Whether the scheduled event is active or canceled.
            sort: Order results by the specified field and direction.
            min_start_time: Include events with start times after this time.
            max_start_time: Include events with start times prior to this time.
            count: The number of rows to return (1-100).
            group: Return events scheduled with the group associated with this URI.
            auto_paginate: If True, yields items across multiple pages automatically.
        """
        path = "/scheduled_events"
        params: Dict[str, Any] = {}

        if user:
            params["user"] = user
        if organization:
            params["organization"] = organization
        if invitee_email:
            params["invitee_email"] = invitee_email
        if status:
            params["status"] = status
        if sort:
            params["sort"] = sort
        if min_start_time:
            params["min_start_time"] = min_start_time
        if max_start_time:
            params["max_start_time"] = max_start_time
        if count is not None:
            params["count"] = count
        if group:
            params["group"] = group

        while True:
            response_data = self._request("GET", path, params=params)
            
            # Yield items from the collection if present
            collection = response_data.get("collection", [])
            for item in collection:
                yield item

            # Handle keyset-based pagination if auto_paginate is enabled
            if not auto_paginate:
                break

            pagination = response_data.get("pagination", {})
            next_page_token = pagination.get("next_page_token")
            
            if not next_page_token:
                break
                
            params["page_token"] = next_page_token


if __name__ == "__main__":
    # Example usage:
    # Ensure CALENDLY_API_TOKEN is set in your environment before running this example.
    try:
        client = CalendlyAPIClient()
        
        org_uuid = "example-org-uuid"
        logger.info("Fetching organization info...")
        # org_info = client.get_organization(org_uuid)
        
        membership_uuid = "example-membership-uuid"
        logger.info("Fetching organization membership info...")
        # membership_info = client.get_organization_membership(membership_uuid)
        
        logger.info("Fetching scheduled events with auto-pagination...")
        # for event in client.get_scheduled_events(organization=f"https://api.calendly.com/organizations/{org_uuid}", auto_paginate=True):
        #     print(event)

    except (ValueError, CalendlyAPIError) as e:
        logger.error("An error occurred during API integration execution: %s", e)