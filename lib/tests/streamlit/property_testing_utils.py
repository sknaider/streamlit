# Copyright (c) Streamlit Inc. (2018-2022) Snowflake Inc. (2022-2025)
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Property-based testing utilities and strategies for Streamlit.

This module provides Hypothesis strategies for testing Streamlit components
and functionality with generated test data.
"""

from __future__ import annotations

from hypothesis import strategies as st
from hypothesis.strategies import SearchStrategy

# Custom strategies for Streamlit data types


@st.composite
def streamlit_session_ids(draw: st.DrawFn) -> str:
    """Generate valid Streamlit session IDs.

    Returns
    -------
    str
        A valid session ID string
    """
    # Session IDs are typically UUID-like strings
    return draw(st.uuids()).hex


@st.composite
def streamlit_widget_ids(draw: st.DrawFn) -> str:
    """Generate valid widget IDs.

    Returns
    -------
    str
        A valid widget ID
    """
    # Widget IDs are alphanumeric with optional underscores/dashes
    return draw(
        st.text(
            alphabet=st.characters(
                whitelist_categories=("Lu", "Ll", "Nd"),
                whitelist_characters="_-",
            ),
            min_size=1,
            max_size=50,
        )
    )


@st.composite
def config_values(draw: st.DrawFn) -> dict[str, str | int | bool | float]:
    """Generate valid configuration dictionaries.

    Returns
    -------
    dict
        A configuration dictionary
    """
    return draw(
        st.dictionaries(
            keys=st.text(
                alphabet=st.characters(whitelist_categories=("Lu", "Ll")),
                min_size=3,
                max_size=20,
            ),
            values=st.one_of(
                st.text(min_size=0, max_size=100),
                st.integers(min_value=0, max_value=10000),
                st.booleans(),
                st.floats(allow_nan=False, allow_infinity=False),
            ),
            min_size=0,
            max_size=10,
        )
    )


@st.composite
def http_headers(draw: st.DrawFn) -> dict[str, str]:
    """Generate valid HTTP headers.

    Returns
    -------
    dict
        HTTP headers dictionary
    """
    common_headers = [
        "User-Agent",
        "Accept",
        "Accept-Language",
        "Content-Type",
        "Authorization",
        "Cookie",
        "Referer",
        "Origin",
    ]

    selected_headers = draw(st.lists(st.sampled_from(common_headers), unique=True))

    return {
        header: draw(
            st.text(
                alphabet=st.characters(
                    blacklist_categories=("Cc", "Cs"),
                    min_codepoint=0x20,
                    max_codepoint=0x7E,
                ),
                min_size=1,
                max_size=100,
            )
        )
        for header in selected_headers
    }


@st.composite
def safe_file_paths(draw: st.DrawFn) -> str:
    """Generate safe file paths (no directory traversal).

    Returns
    -------
    str
        A safe file path
    """
    # Generate path components without .. or /
    components = draw(
        st.lists(
            st.text(
                alphabet=st.characters(
                    whitelist_categories=("Lu", "Ll", "Nd"),
                    whitelist_characters="_-",
                ),
                min_size=1,
                max_size=20,
            ).filter(lambda x: x not in (".", "..")),
            min_size=1,
            max_size=5,
        )
    )

    return "/".join(components)


@st.composite
def streamlit_markdown(draw: st.DrawFn) -> str:
    """Generate valid Streamlit markdown content.

    Returns
    -------
    str
        Markdown content
    """
    # Simple markdown with common elements
    elements = draw(
        st.lists(
            st.one_of(
                st.text(min_size=1, max_size=100),  # Plain text
                st.builds(lambda x: f"**{x}**", st.text(min_size=1, max_size=50)),  # Bold
                st.builds(lambda x: f"*{x}*", st.text(min_size=1, max_size=50)),  # Italic
                st.builds(lambda x: f"# {x}", st.text(min_size=1, max_size=50)),  # Header
                st.builds(
                    lambda x, y: f"[{x}]({y})",
                    st.text(min_size=1, max_size=30),
                    st.from_regex(r"https?://[a-z0-9.]+", fullmatch=True),
                ),  # Link
            ),
            min_size=1,
            max_size=10,
        )
    )

    return "\n\n".join(elements)


@st.composite
def dataframe_data(draw: st.DrawFn) -> dict[str, list]:
    """Generate data suitable for creating pandas DataFrames.

    Returns
    -------
    dict
        Dictionary with column names and data
    """
    num_rows = draw(st.integers(min_value=1, max_value=100))
    num_cols = draw(st.integers(min_value=1, max_value=10))

    columns = [f"col_{i}" for i in range(num_cols)]

    data = {}
    for col in columns:
        data_type = draw(st.sampled_from(["int", "float", "str", "bool"]))

        if data_type == "int":
            data[col] = draw(st.lists(st.integers(), min_size=num_rows, max_size=num_rows))
        elif data_type == "float":
            data[col] = draw(
                st.lists(
                    st.floats(allow_nan=False, allow_infinity=False),
                    min_size=num_rows,
                    max_size=num_rows,
                )
            )
        elif data_type == "str":
            data[col] = draw(
                st.lists(
                    st.text(max_size=50),
                    min_size=num_rows,
                    max_size=num_rows,
                )
            )
        else:  # bool
            data[col] = draw(st.lists(st.booleans(), min_size=num_rows, max_size=num_rows))

    return data


# Export all strategies
__all__ = [
    "streamlit_session_ids",
    "streamlit_widget_ids",
    "config_values",
    "http_headers",
    "safe_file_paths",
    "streamlit_markdown",
    "dataframe_data",
]
