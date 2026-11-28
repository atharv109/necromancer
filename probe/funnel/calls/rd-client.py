rd_client.RDClient("client-id", "secret", "https://example.com/cb").headers
rd_client.RDClient("client-id", "secret", "https://example.com/cb", access_token="tok-123").headers
rd_client.RDClient("c", "s", "r", access_token="").headers
rd_client.RDClient("c", "s", "r", access_token=12345).headers
rd_client.RDClient("c", "s", "r", access_token="ünïcode").headers
rd_client.RDClient("c", "s", "r", access_token=None).missing_token
rd_client.RDClient("c", "s", "r", access_token="").missing_token
rd_client.RDClient("c", "s", "r", access_token="t").missing_token
rd_client.RDClient("c", "s", "r").build_url("/v1/items")
rd_client.RDClient("c", "s", "r").build_url("")
rd_client.RDClient("c", "s", "r").build_url(None)
rd_client.RDClient("c", "s", "r").build_url("/x?a=1&b=2")
rd_client.RDClient.supports_body("POST")
rd_client.RDClient.supports_body("get")
rd_client.RDClient.supports_body("Delete")
rd_client.RDClient.supports_body("PATCH")
rd_client.RDClient.supports_body("")
rd_client.RDClient("a b", "s&t", "https://x.y/cb?x=1&y=2").no_access_token()
rd_client.RDClient("c", "s", "r").authorize()
rd_client.RDClient("c", "s", None).authorize()
rd_client.RDClient("c", "s", "", access_token=None).no_access_token()
rd_client.MissingAuthorizationError("needs login", "https://auth.example")
rd_client.MissingAuthorizationError("m", "u", "extra", 3)
rd_client.RDClient("c", "s", "r", code="abc", refresh_token=None).missing_token
