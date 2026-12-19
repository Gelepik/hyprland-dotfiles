import QtQuick
import QtQuick.Controls

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: "#0b0b10"

    readonly property color accent: (config.accent !== undefined && config.accent !== "") ? config.accent : "#c9631e"
    readonly property string fam: "JetBrainsMono NF"
    property int sessionIndex: sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : 0
    property string userName: (userModel.lastUser !== undefined && userModel.lastUser !== "")
                              ? userModel.lastUser : userModel.data(userModel.index(0, 0), Qt.UserRole + 1)
    property date now: new Date()
    property bool failed: false
    property bool busy: false

    readonly property var days: ["ВС", "ПН", "ВТ", "СР", "ЧТ", "ПТ", "СБ"]
    readonly property var months: ["ЯНВ", "ФЕВ", "МАР", "АПР", "МАЯ", "ИЮН", "ИЮЛ", "АВГ", "СЕН", "ОКТ", "НОЯ", "ДЕК"]

    function pad(n) { return n < 10 ? "0" + n : "" + n }
    function sessionName() {
        var n = sessionModel.data(sessionModel.index(sessionIndex, 0), Qt.UserRole + 4)
        return n ? n : "Сеанс"
    }
    function doLogin() {
        if (pw.text.length === 0)
            return
        failed = false
        busy = true
        sddm.login(userName, pw.text, sessionIndex)
    }

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.now = new Date()
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            root.failed = true
            root.busy = false
            pw.text = ""
            shake.start()
            pw.forceActiveFocus()
        }
    }

    // ---------- фон ----------
    Image {
        anchors.fill: parent
        source: "background.jpg"
        fillMode: Image.PreserveAspectCrop
    }
    Rectangle {
        anchors.fill: parent
        color: "#000000"
        opacity: 0.25
    }

    // ---------- плашка слева сверху ----------
    Rectangle {
        x: 32
        y: 32
        height: 36
        width: welcome.width + 40
        radius: 18
        color: "#cc12121a"
        border.color: "#22ffffff"
        border.width: 1
        Text {
            id: welcome
            anchors.centerIn: parent
            text: "✦   ДОБРО ПОЖАЛОВАТЬ!"
            color: "#e8eaf2"
            font.family: root.fam
            font.pixelSize: 11
            font.bold: true
            font.letterSpacing: 2
        }
    }

    // ---------- справа сверху ----------
    Row {
        anchors.right: parent.right
        anchors.rightMargin: 32
        y: 32
        spacing: 12

        Rectangle {
            height: 36
            width: sess.width + 36
            radius: 18
            color: "#cc12121a"
            border.color: "#22ffffff"
            border.width: 1
            Text {
                id: sess
                anchors.centerIn: parent
                text: root.sessionName() + "   ▾"
                color: "#e8eaf2"
                font.family: root.fam
                font.pixelSize: 12
                font.bold: true
            }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.sessionIndex = (root.sessionIndex + 1) % Math.max(1, sessionModel.rowCount())
            }
        }

        Rectangle {
            height: 36
            width: btns.width + 16
            radius: 18
            color: "#cc12121a"
            border.color: "#22ffffff"
            border.width: 1
            Row {
                id: btns
                anchors.centerIn: parent
                spacing: 4
                Repeater {
                    model: [
                        { glyph: "\uf186", act: 0, ok: sddm.canSuspend },
                        { glyph: "\uf021", act: 1, ok: sddm.canReboot },
                        { glyph: "\uf011", act: 2, ok: sddm.canPowerOff }
                    ]
                    delegate: Rectangle {
                        visible: modelData.ok
                        width: modelData.ok ? 30 : 0
                        height: 28
                        radius: 14
                        color: ma.containsMouse ? "#33ffffff" : "transparent"
                        Text {
                            anchors.centerIn: parent
                            text: modelData.glyph
                            color: modelData.act === 2 ? root.accent : "#e8eaf2"
                            font.family: root.fam
                            font.pixelSize: 14
                        }
                        MouseArea {
                            id: ma
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                if (modelData.act === 0) sddm.suspend()
                                else if (modelData.act === 1) sddm.reboot()
                                else sddm.powerOff()
                            }
                        }
                    }
                }
            }
        }
    }

    // ---------- центр ----------
    Column {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 20
        spacing: 22

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 6
            Text {
                text: root.pad(root.now.getHours())
                color: "#ffffff"
                font.family: root.fam
                font.pixelSize: 96
                font.bold: true
            }
            Text {
                text: ":"
                color: "#8b93b8"
                font.family: root.fam
                font.pixelSize: 96
            }
            Text {
                text: root.pad(root.now.getMinutes())
                color: "#b8c2e6"
                font.family: root.fam
                font.pixelSize: 96
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.days[root.now.getDay()] + "  ·  " + root.now.getDate() + " "
                  + root.months[root.now.getMonth()] + "  ·  " + root.now.getFullYear()
            color: "#8b8da3"
            font.family: root.fam
            font.pixelSize: 14
            font.bold: true
            font.letterSpacing: 3
        }

        Item { width: 1; height: 4 }

        Rectangle {
            id: card
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.horizontalCenterOffset: 0
            width: 400
            height: 204
            radius: 22
            color: "#d90b0b10"
            border.color: "#40ffffff"
            border.width: 1

            SequentialAnimation {
                id: shake
                NumberAnimation { target: card; property: "anchors.horizontalCenterOffset"; to: -14; duration: 50 }
                NumberAnimation { target: card; property: "anchors.horizontalCenterOffset"; to: 14; duration: 80 }
                NumberAnimation { target: card; property: "anchors.horizontalCenterOffset"; to: -8; duration: 70 }
                NumberAnimation { target: card; property: "anchors.horizontalCenterOffset"; to: 0; duration: 50 }
            }

            // аватар
            Rectangle {
                x: 24
                y: 24
                width: 54
                height: 54
                radius: 27
                color: "#1a1a24"
                border.color: "#88ffffff"
                border.width: 2
                Image {
                    anchors.fill: parent
                    anchors.margins: 3
                    source: "avatar.png"
                    fillMode: Image.PreserveAspectCrop
                    smooth: true
                }
            }

            Column {
                x: 92
                y: 30
                spacing: 4
                Text {
                    text: root.userName
                    color: "#ffffff"
                    font.family: root.fam
                    font.pixelSize: 17
                    font.bold: true
                }
                Text {
                    text: "@" + sddm.hostName
                    color: "#6b6d83"
                    font.family: root.fam
                    font.pixelSize: 11
                }
            }

            TextField {
                id: pw
                x: 24
                y: 98
                width: 352
                height: 46
                echoMode: TextInput.Password
                placeholderText: "Введите пароль…"
                placeholderTextColor: "#6b6d83"
                color: "#e8eaf2"
                font.family: root.fam
                font.pixelSize: 14
                leftPadding: 46
                verticalAlignment: TextInput.AlignVCenter
                selectByMouse: true
                background: Rectangle {
                    radius: 14
                    color: "#1a1a24"
                    border.width: 2
                    border.color: root.failed ? "#f38ba8" : (pw.activeFocus ? root.accent : "#33ffffff")
                }
                Text {
                    x: 16
                    anchors.verticalCenter: parent.verticalCenter
                    text: "\uf023"
                    color: pw.activeFocus ? root.accent : "#8b8da3"
                    font.family: root.fam
                    font.pixelSize: 15
                }
                onTextChanged: if (text.length > 0) root.failed = false
                Keys.onPressed: function (event) {
                    if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                        root.doLogin()
                        event.accepted = true
                    } else if (event.key === Qt.Key_Escape) {
                        text = ""
                        event.accepted = true
                    }
                }
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                y: 160
                text: root.failed ? "Неверный пароль"
                      : (root.busy ? "Входим…"
                      : (keyboard.capsLock ? "Включён Caps Lock" : "Enter — войти   •   Esc — очистить"))
                color: root.failed ? "#f38ba8" : (root.busy ? root.accent : (keyboard.capsLock ? "#e0b862" : "#6b6d83"))
                font.family: root.fam
                font.pixelSize: 11
            }
        }
    }

    Component.onCompleted: pw.forceActiveFocus()
}
