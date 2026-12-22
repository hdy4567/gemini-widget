package com.hdy4567.geminiwidget.googlebook

import org.junit.Assert.assertEquals
import org.junit.Test

class DefaultLayoutTest {
    /** Expected values come from widgets/layout.py. */
    @Test
    fun samePlacesAsTheDesktop() {
        assertEquals(1336 to 375, DefaultLayout.position(Kind.GEMINI, 1707, 1067))
        assertEquals(852 to 8, DefaultLayout.position(Kind.PHOTO, 1707, 1067))
        assertEquals(1336 to 40, DefaultLayout.position(Kind.EARTH, 1707, 1067))
        assertEquals(1543 to 382, DefaultLayout.position(Kind.GEMINI, 1920, 1200))
        assertEquals(1059 to 15, DefaultLayout.position(Kind.PHOTO, 1920, 1200))
        assertEquals(1543 to 47, DefaultLayout.position(Kind.EARTH, 1920, 1200))
        assertEquals(922 to 367, DefaultLayout.position(Kind.GEMINI, 1280, 800))
        assertEquals(438 to 0, DefaultLayout.position(Kind.PHOTO, 1280, 800))
        assertEquals(922 to 32, DefaultLayout.position(Kind.EARTH, 1280, 800))
        assertEquals(744 to 367, DefaultLayout.position(Kind.GEMINI, 1097, 686))
        assertEquals(260 to 0, DefaultLayout.position(Kind.PHOTO, 1097, 686))
        assertEquals(744 to 32, DefaultLayout.position(Kind.EARTH, 1097, 686))
    }
}
