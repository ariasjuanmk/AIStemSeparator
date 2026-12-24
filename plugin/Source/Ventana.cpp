#include "Ventana.h"

namespace
{
    const juce::Colour fondo { 0xff15191c }, panel { 0xff1d2327 }, tarjeta { 0xff252c31 }, linea { 0xff323b41 },
                       texto { 0xffeef2f3 }, suave { 0xffa3b0b7 }, rojo { 0xffff9b8f }, verde { 0xff5cc8b0 };

    juce::String u (const char* s)      { return juce::String::fromUTF8 (s); }

    juce::Colour colorDe (const juce::String& c)
    {
        if (c == "voz")  return juce::Colour (0xffff8f7a);
        if (c == "gui")  return juce::Colour (0xff8fcf6a);
        if (c == "bat")  return juce::Colour (0xfff3c14b);
        if (c == "tec")  return juce::Colour (0xff6db5f0);
        if (c == "cue")  return juce::Colour (0xffc49bf2);
        if (c == "vie")  return juce::Colour (0xff5cc8b0);
        if (c == "cine") return juce::Colour (0xfff08fc0);
        return juce::Colour (0xffb4bfc5);
    }

    juce::String reloj (int s)          { return juce::String (s / 60) + ":" + juce::String (s % 60).paddedLeft ('0', 2); }
    const char* formatosDeAudio = "*.wav;*.mp3;*.flac;*.ogg;*.m4a;*.aac;*.aif;*.aiff;*.mp4;*.mov;*.mkv";
}

Estilo::Estilo()
{
    setColour (juce::ResizableWindow::backgroundColourId, fondo);
    setColour (juce::TextButton::buttonColourId, panel);
    setColour (juce::TextButton::textColourOffId, texto);
    setColour (juce::TextButton::textColourOnId, texto);
    setColour (juce::ComboBox::backgroundColourId, fondo);
    setColour (juce::ComboBox::outlineColourId, linea);
    setColour (juce::ComboBox::textColourId, texto);
    setColour (juce::ComboBox::arrowColourId, suave);
    setColour (juce::PopupMenu::backgroundColourId, panel);
    setColour (juce::PopupMenu::textColourId, texto);
    setColour (juce::PopupMenu::highlightedBackgroundColourId, linea);
    setColour (juce::Label::textColourId, texto);
    setColour (juce::ProgressBar::backgroundColourId, linea);
    setColour (juce::ProgressBar::foregroundColourId, texto);
    setColour (juce::ScrollBar::thumbColourId, juce::Colour (0xff58656d));
}

void Estilo::drawButtonBackground (juce::Graphics& g, juce::Button& b, const juce::Colour& color, bool sobre, bool apretado)
{
    const auto r = b.getLocalBounds().toFloat().reduced (0.75f);
    g.setColour (color.brighter (apretado ? 0.15f : sobre && b.isEnabled() ? 0.08f : 0.0f).withMultipliedAlpha (b.isEnabled() ? 1.0f : 0.5f));
    g.fillRoundedRectangle (r, 7.0f);
    if (color.getBrightness() < 0.5f)
    {
        g.setColour (juce::Colour (0xff58656d).withMultipliedAlpha (b.isEnabled() ? 1.0f : 0.5f));
        g.drawRoundedRectangle (r, 7.0f, 1.0f);
    }
}

// ---------------------------------------------------------------- tarjetas para elegir

class Ventana::Tarjetas : public juce::Component
{
public:
    explicit Tarjetas (Ventana& v) : ventana (v) {}

    void cargar (const juce::Array<Motor::Familia>& f, const juce::StringArray& online)
    {
        familias = f;
        botones.clear();
        for (auto& fam : familias)
            for (auto& s : fam.stems)
            {
                auto* b = botones.add (new Tarjeta (s.nombre, colorDe (fam.color), online.contains (s.clave)));
                b->setComponentID (s.clave);
                b->setToggleState (ventana.p.elegidos.contains (s.clave), juce::dontSendNotification);
                b->onClick = [this, b] { ventana.p.elegidos.removeString (b->getComponentID());
                                         if (b->getToggleState()) ventana.p.elegidos.add (b->getComponentID());
                                         ventana.actualizar(); };
                addAndMakeVisible (b);
            }
    }

    int acomodar (int ancho)
    {
        titulos.clear();
        const int izquierda = 128, alto = 46, hueco = 7;
        const int columnas = juce::jmax (1, (ancho - izquierda + hueco) / (124 + hueco));
        const float celda = (float) (ancho - izquierda - hueco * (columnas - 1)) / (float) columnas;
        int y = 8, i = 0;
        for (auto& f : familias)
        {
            titulos.add ({ 0, y, izquierda - 12, alto });
            for (int k = 0; k < f.stems.size(); ++k, ++i)
                botones[i]->setBounds (juce::roundToInt ((float) izquierda + (float) (k % columnas) * (celda + (float) hueco)),
                                       y + (k / columnas) * (alto + hueco), (int) celda, alto);
            y += ((f.stems.size() - 1) / columnas + 1) * (alto + hueco) + 11;
        }
        setSize (ancho, y);
        return y;
    }

    void paint (juce::Graphics& g) override
    {
        g.setColour (texto);
        g.setFont (juce::Font (15.0f, juce::Font::bold));
        for (int i = 0; i < titulos.size(); ++i)
            g.drawFittedText (familias[i].titulo, titulos[i], juce::Justification::centredLeft, 2);
    }

private:
    struct Tarjeta : juce::ToggleButton
    {
        Tarjeta (const juce::String& n, juce::Colour c, bool o) : juce::ToggleButton (n), color (c), online (o) {}
        void paintButton (juce::Graphics& g, bool sobre, bool) override
        {
            const auto r = getLocalBounds().toFloat().reduced (0.75f);
            g.setColour (getToggleState() ? tarjeta.interpolatedWith (color, 0.2f) : tarjeta);
            g.fillRoundedRectangle (r, 8.0f);
            if (getToggleState() || sobre || hasKeyboardFocus (false))
            {
                g.setColour (getToggleState() ? color : juce::Colour (0xff58656d));
                g.drawRoundedRectangle (r, 8.0f, 1.5f);
            }
            auto caja = getLocalBounds().reduced (11, 4);
            g.setFont (15.0f);
            g.setColour (texto);
            if (online)
            {
                auto abajo = caja.removeFromBottom (15);
                g.setFont (12.5f);
                g.setColour (suave);
                g.drawText ("Online", abajo, juce::Justification::centredLeft);
                g.setFont (15.0f);
                g.setColour (texto);
            }
            g.drawFittedText (getButtonText(), caja, juce::Justification::centredLeft, 2, 0.9f);
        }
        juce::Colour color; bool online;
    };

    Ventana& ventana;
    juce::Array<Motor::Familia> familias;
    juce::Array<juce::Rectangle<int>> titulos;
    juce::OwnedArray<Tarjeta> botones;
};

// ---------------------------------------------------------------- resultados para arrastrar

class Ventana::Pistas : public juce::Component
{
public:
    explicit Pistas (Ventana& v) : ventana (v) {}

    void cargar()
    {
        const auto archivos = ventana.p.motor.archivos();
        juce::String firma = archivos.getDescription() + juce::String (ventana.p.motor.familias().size());
        if (firma == anterior)
            return;
        anterior = firma;
        filas.clear();
        juce::StringArray todas;
        juce::StringArray vistas;
        for (auto& f : ventana.p.motor.familias())
            for (auto& s : f.stems)
                if (archivos.containsKey (s.clave))
                {
                    agregar (s.nombre, colorDe (f.color), { archivos[s.clave] });
                    todas.add (archivos[s.clave]);
                    vistas.add (s.clave);
                }
        for (auto& k : archivos.getAllKeys())       // sin motor encendido no hay catálogo
            if (! vistas.contains (k))
            {
                agregar (juce::File (archivos[k]).getFileNameWithoutExtension(), suave, { archivos[k] });
                todas.add (archivos[k]);
            }
        if (todas.size() > 1)
            agregar ("Todas juntas", texto, todas);
        acomodar (getWidth());
    }

    void acomodar (int ancho)
    {
        int y = 6;
        for (auto* f : filas) { f->setBounds (0, y, ancho, 44); y += 50; }
        setSize (ancho, juce::jmax (y, 60));
    }

    int cantidad() const    { return filas.size(); }

private:
    struct Fila : juce::Component
    {
        Fila (Ventana& v, const juce::String& n, juce::Colour c, const juce::StringArray& f)
            : ventana (v), nombre (n), color (c), archivos (f)
        {
            setMouseCursor (juce::MouseCursor::DraggingHandCursor);
            if (archivos.size() == 1)
            {
                addAndMakeVisible (boton);
                boton.setMouseCursor (juce::MouseCursor::NormalCursor);
                boton.onClick = [this]
                {
                    const juce::File x (archivos[0]);
                    if (ventana.p.sonando() == x) ventana.p.callar(); else ventana.p.escuchar (x);
                    ventana.pistas->repaint();
                };
            }
        }
        void resized() override     { boton.setBounds (getWidth() - 100, 7, 92, 30); }
        void paint (juce::Graphics& g) override
        {
            boton.setButtonText (archivos.size() == 1 && ventana.p.sonando() == juce::File (archivos[0]) ? "Parar" : "Escuchar");
            const auto r = getLocalBounds().toFloat().reduced (0.75f);
            g.setColour (tarjeta);
            g.fillRoundedRectangle (r, 8.0f);
            if (isMouseOver (true)) { g.setColour (color); g.drawRoundedRectangle (r, 8.0f, 1.5f); }
            g.setColour (color);
            for (int i = 0; i < 3; ++i)
                for (int k = 0; k < 2; ++k)
                    g.fillEllipse (14.0f + (float) k * 6.0f, 14.0f + (float) i * 6.0f, 3.0f, 3.0f);
            g.setColour (texto);
            g.setFont (16.0f);
            g.drawText (nombre, 40, 0, getWidth() - 320, getHeight(), juce::Justification::centredLeft);
            g.setColour (suave);
            g.setFont (14.0f);
            g.drawText (u ("Arrastrá al DAW"), getWidth() - 270, 0, 155, getHeight(), juce::Justification::centredRight);
        }
        void mouseEnter (const juce::MouseEvent&) override  { repaint(); }
        void mouseExit (const juce::MouseEvent&) override   { repaint(); }
        void mouseDrag (const juce::MouseEvent& e) override
        {
            if (! arrastrando && e.getDistanceFromDragStart() > 5)
            {
                arrastrando = true;
                juce::DragAndDropContainer::performExternalDragDropOfFiles (archivos, false, this);
            }
        }
        void mouseUp (const juce::MouseEvent&) override     { arrastrando = false; }
        void mouseDown (const juce::MouseEvent&) override   { arrastrando = false; }

        Ventana& ventana;
        juce::String nombre; juce::Colour color; juce::StringArray archivos;
        juce::TextButton boton;
        bool arrastrando = false;
    };

    void agregar (const juce::String& n, juce::Colour c, const juce::StringArray& f)
    {
        addAndMakeVisible (filas.add (new Fila (ventana, n, c, f)));
    }

    Ventana& ventana;
    juce::OwnedArray<Fila> filas;
    juce::String anterior { "-" };
};

// ---------------------------------------------------------------- ventana

Ventana::Ventana (Procesador& pr) : AudioProcessorEditor (pr), p (pr)
{
    setLookAndFeel (&estilo);
    tarjetas = std::make_unique<Tarjetas> (*this);
    pistas = std::make_unique<Pistas> (*this);

    titulo.setText ("AI Stems Separator", juce::dontSendNotification);
    titulo.setFont (juce::Font (18.0f, juce::Font::bold));
    conexion.setFont (juce::Font (14.0f));
    archivo.setFont (juce::Font (16.0f));
    archivo.setInterceptsMouseClicks (false, false);
    mensaje.setFont (juce::Font (14.5f));
    mensaje.setColour (juce::Label::textColourId, suave);
    mensaje.setMinimumHorizontalScale (0.85f);

    calidad.addItem (u ("Rápida"), 1);
    calidad.addItem ("Calidad normal", 2);
    calidad.addItem (u ("Calidad máxima"), 3);
    calidad.setSelectedId (p.calidad == "rapida" ? 1 : p.calidad == "maxima" ? 3 : 2, juce::dontSendNotification);
    calidad.onChange = [this] { p.calidad = calidad.getSelectedId() == 1 ? "rapida" : calidad.getSelectedId() == 3 ? "maxima" : "normal"; };

    separar.setColour (juce::TextButton::buttonColourId, texto);
    separar.setColour (juce::TextButton::textColourOffId, fondo);
    barra.setPercentageDisplay (false);

    visorTarjetas.setViewedComponent (tarjetas.get(), false);
    visorPistas.setViewedComponent (pistas.get(), false);
    visorTarjetas.setScrollBarsShown (true, false);
    visorPistas.setScrollBarsShown (true, false);

    for (auto* c : std::initializer_list<juce::Component*> { &titulo, &conexion, &archivo, &mensaje, &abrirArchivo, &grabar, &encender,
                                                            &separar, &cambiarVista, &cancelar, &carpeta, &calidad, &barra,
                                                            &visorTarjetas, &visorPistas })
        addChildComponent (c);
    for (auto* c : std::initializer_list<juce::Component*> { &titulo, &conexion, &archivo, &mensaje })
        c->setVisible (true);

    abrirArchivo.onClick = [this]
    {
        selector = std::make_unique<juce::FileChooser> (u ("Elegí un audio o un video"), p.entrada, formatosDeAudio);
        selector->launchAsync (juce::FileBrowserComponent::openMode | juce::FileBrowserComponent::canSelectFiles,
                               [this] (const juce::FileChooser& f) { if (f.getResult().existsAsFile()) elegir (f.getResult()); });
    };
    grabar.onClick = [this]
    {
        if (p.grabacion() == Procesador::Grabacion::apagada) p.armar(); else p.detenerGrabacion();
        actualizar();
    };
    encender.onClick = [this] { p.motor.arrancar(); actualizar(); };
    separar.onClick = [this]
    {
        for (auto& o : p.motor.online())
            if (p.elegidos.contains (o) && ! p.motor.estado().tieneClave)
            {
                juce::AlertWindow::showOkCancelBox (juce::MessageBoxIconType::InfoIcon, "Falta la clave de MVSEP",
                    u ("Guitarra líder y rítmica se separan online. Cargá tu clave en la aplicación, con el botón \"Clave de MVSEP\", y volvé a probar."),
                    u ("Abrir aplicación"), "Cancelar", this,
                    juce::ModalCallbackFunction::create ([this] (int r) { if (r == 1) p.motor.abrirAplicacion(); }));
                return;
            }
        p.callar();
        p.motor.separar (p.entrada, p.elegidos, p.calidad);
        mostrarResultados (true);
    };
    cambiarVista.onClick = [this] { mostrarResultados (! enResultados); };
    cancelar.onClick = [this] { p.motor.cancelar(); };
    carpeta.onClick = [this] { const auto a = p.motor.archivos(); if (a.size() > 0) juce::File (a.getAllValues()[0]).revealToUser(); };

    setResizable (true, true);
    setResizeLimits (620, 420, 1500, 1200);
    setSize (880, 620);
    mostrarResultados (p.motor.trabajando() || p.motor.archivos().size() > 0);
    startTimerHz (4);
}

Ventana::~Ventana()     { setLookAndFeel (nullptr); }

bool Ventana::isInterestedInFileDrag (const juce::StringArray& f)
{
    return f.size() == 1 && juce::File (f[0]).hasFileExtension (juce::String (formatosDeAudio).replace ("*", ""));
}

void Ventana::filesDropped (const juce::StringArray& f, int, int)
{
    encima = false;
    elegir (juce::File (f[0]));
    repaint();
}

void Ventana::elegir (const juce::File& f)
{
    p.detenerGrabacion();
    p.entrada = f;
    if (! p.motor.trabajando())
        mostrarResultados (false);
    actualizar();
}

void Ventana::mostrarResultados (bool si)
{
    enResultados = si;
    actualizar();
    resized();
}

void Ventana::timerCallback()
{
    p.revisarGrabacion();
    actualizar();
}

void Ventana::actualizar()
{
    const auto e = p.motor.estado();
    const bool trabaja = p.motor.trabajando();
    const auto g = p.grabacion();

    const auto familias = p.motor.familias();
    if (tarjetas->getNumChildComponents() == 0 && ! familias.isEmpty())
    {
        tarjetas->cargar (familias, p.motor.online());
        resized();
    }
    pistas->cargar();

    // Conexión
    conexion.setText (e.conectado ? (e.placa.isEmpty() ? juce::String ("Motor listo, sin placa NVIDIA") : "Motor listo: " + e.placa)
                      : e.arrancando ? u ("Encendiendo el motor")
                      : p.motor.instalado() ? "Motor apagado" : u ("Instalá la aplicación AI Stems Separator"),
                      juce::dontSendNotification);
    conexion.setColour (juce::Label::textColourId, e.conectado ? verde : suave);
    encender.setButtonText ("Encender motor");
    encender.setVisible (! e.conectado && ! e.arrancando && p.motor.instalado());

    // Entrada
    const bool hay = p.entrada.existsAsFile();
    archivo.setText (g == Procesador::Grabacion::armada     ? u ("Listo para grabar: dale play en el DAW")
                     : g == Procesador::Grabacion::grabando ? "Grabando " + reloj ((int) p.segundosGrabados())
                     : hay ? p.entrada.getFileName() : u ("Arrastrá un audio acá, elegí un archivo o grabá la pista"),
                     juce::dontSendNotification);
    archivo.setColour (juce::Label::textColourId, g == Procesador::Grabacion::grabando ? rojo : texto);
    grabar.setButtonText (g == Procesador::Grabacion::apagada ? "Grabar pista" : g == Procesador::Grabacion::armada ? "No grabar" : "Terminar");
    abrirArchivo.setVisible (true);
    grabar.setVisible (true);

    // Abajo
    avance = trabaja ? e.avance : 0.0;
    barra.setVisible (trabaja);
    cancelar.setVisible (trabaja);
    visorTarjetas.setVisible (! enResultados && tarjetas->getNumChildComponents() > 0);
    visorPistas.setVisible (enResultados && pistas->cantidad() > 0);
    carpeta.setVisible (enResultados && p.motor.archivos().size() > 0);
    calidad.setVisible (! enResultados);
    separar.setVisible (! enResultados);
    cambiarVista.setButtonText (enResultados ? "Elegir pistas" : "Ver resultados");
    cambiarVista.setVisible (! trabaja && (enResultados || p.motor.archivos().size() > 0));

    const int n = p.elegidos.size();
    separar.setEnabled (e.conectado && ! e.ocupado && ! trabaja && hay && n > 0 && g == Procesador::Grabacion::apagada);
    separar.setButtonText (n == 1 ? "Separar 1 pista" : "Separar " + juce::String (n) + " pistas");

    juce::String m;
    bool malo = false;
    if (trabaja)
        m = e.etapa + (e.detalle.isNotEmpty() ? ". " + e.detalle : juce::String()) + ". " + reloj (e.transcurrido);
    else if (e.error.isNotEmpty())
    {
        m = e.error;
        malo = true;
    }
    else if (enResultados && ! e.avisos.isEmpty())
    {
        m = e.avisos.joinIntoString (". ");
        malo = true;
    }
    else if (! enResultados && e.conectado && e.ocupado)
        m = u ("El motor está ocupado con otra separación");
    else if (! enResultados && ! e.conectado)
        m = p.motor.instalado() ? u ("Encendé el motor para ver los instrumentos") : juce::String();
    mensaje.setText (m, juce::dontSendNotification);
    mensaje.setColour (juce::Label::textColourId, malo ? rojo : suave);

    const juce::String firma = juce::String ((int) barra.isVisible()) + juce::String ((int) carpeta.isVisible())
                             + juce::String ((int) cambiarVista.isVisible()) + juce::String ((int) encender.isVisible());
    if (firma != getProperties()["firma"].toString())
    {
        getProperties().set ("firma", firma);
        resized();
    }
}

void Ventana::paint (juce::Graphics& g)
{
    g.fillAll (fondo);
    g.setColour (panel);
    g.fillRect (0, 0, getWidth(), 112);
    g.fillRect (0, getHeight() - 60, getWidth(), 60);
    g.setColour (linea);
    g.fillRect (0, 112, getWidth(), 1);
    g.fillRect (0, getHeight() - 60, getWidth(), 1);

    const auto z = zona.toFloat().reduced (0.75f);
    g.setColour (encima ? panel.brighter (0.12f) : panel);
    g.fillRoundedRectangle (z, 9.0f);
    juce::Path borde, punteado;
    borde.addRoundedRectangle (z, 9.0f);
    const float guiones[] { 5.0f, 4.0f };
    juce::PathStrokeType (1.4f).createDashedStroke (punteado, borde, guiones, 2);
    g.setColour (encima ? texto : juce::Colour (0xff58656d));
    g.fillPath (punteado);
}

void Ventana::resized()
{
    auto r = getLocalBounds();
    auto arriba = r.removeFromTop (112).reduced (16, 0);
    auto fila = arriba.removeFromTop (48);
    titulo.setBounds (fila.removeFromLeft (200));
    if (encender.isVisible())
        encender.setBounds (fila.removeFromRight (140).reduced (0, 8));
    conexion.setBounds (fila);
    auto fila2 = arriba.removeFromTop (50);
    grabar.setBounds (fila2.removeFromRight (120).reduced (0, 6));
    fila2.removeFromRight (8);
    abrirArchivo.setBounds (fila2.removeFromRight (125).reduced (0, 6));
    fila2.removeFromRight (10);
    zona = fila2;
    archivo.setBounds (zona.reduced (10, 2));

    auto abajo = r.removeFromBottom (60).reduced (16, 11);
    if (! enResultados)
    {
        separar.setBounds (abajo.removeFromRight (180));
        abajo.removeFromRight (10);
        calidad.setBounds (abajo.removeFromRight (155));
        abajo.removeFromRight (10);
    }
    for (auto* b : { &cambiarVista, &carpeta, &cancelar })
        if (b->isVisible())
        {
            b->setBounds (abajo.removeFromRight (130));
            abajo.removeFromRight (10);
        }
    mensaje.setBounds (abajo);

    if (barra.isVisible())
        barra.setBounds (r.removeFromTop (10).withTrimmedTop (1));
    auto cuerpo = r.reduced (16, 4);
    visorTarjetas.setBounds (cuerpo);
    visorPistas.setBounds (cuerpo);
    tarjetas->acomodar (cuerpo.getWidth() - 14);
    pistas->acomodar (cuerpo.getWidth() - 14);
    repaint();
}
